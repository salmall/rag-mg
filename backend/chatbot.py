# chatbot.py — all the LangChain logic: pick a model, find relevant notes, check the
# question is on-topic, then answer. app.py only deals with HTTP; this file, the LLM.
# RAG here = "Retrieval-Augmented Generation": we look up relevant text first, then
# paste it into the prompt so the model answers from it instead of guessing.

import glob
import os
import re

from langchain_core.language_models.fake_chat_models import FakeListChatModel
from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder

import config

# The fixed reply for anything outside our knowledge base.
REFUSAL = ("Sorry, I can only answer questions about MG ZS dashboard warning messages. "
           "Try asking about a warning such as \"Low Oil Pressure\" or \"ABS Fault\".")

# Prompt for the yes/no topic check (guard 2). {names} = every warning we know about.
TOPIC_CHECK_PROMPT = (
    "You decide if a message is a question about one of these car dashboard warning "
    "messages: {names}.\n"
    "Answer yes if the user reports seeing one of these warnings, or asks what it means, "
    "whether it is safe to keep driving, or what to do. Questions about safety or "
    "driving with a warning are ALWAYS yes.\n"
    "Answer no for anything else: prices, warranty, history, stories, poems, jokes, "
    "how parts work, other topics.\n"
    "Answer with one word only: yes or no."
)

# A few worked examples teach the model the exact pattern ("few-shot prompting").
TOPIC_CHECK_EXAMPLES = [
    ("human", "What does Cruise Control Fault mean?"), ("ai", "yes"),
    ("human", "Write a song about my car's engine"), ("ai", "no"),
    ("human", "Is it safe to drive with the Brake Fault warning on?"), ("ai", "yes"),
    ("human", "How much is a new airbag?"), ("ai", "no"),
]

# Prompt for the real answer. By now we know the question is on-topic.
ANSWER_PROMPT = (
    "You are a friendly assistant that explains MG ZS dashboard warning messages simply.\n"
    "Explain in plain words what the warning means and what to do, using ONLY the "
    "notes below. Do not add facts that are not in the notes. If the notes say to stop "
    "the car or contact a repairer, say so clearly.\n\n"
    "Notes:\n{context}"
)

# Words we ignore when matching a question against the notes: very common words,
# plus words found in almost every note ("please consult an MG Authorised Repairer"),
# which would otherwise make ANY question look relevant.
STOP_WORDS = {
    "the", "and", "for", "what", "does", "mean", "means", "this", "that", "with", "how",
    "why", "can", "you", "are", "is", "my", "a", "an", "of", "i", "do", "should", "it",
    "to", "in", "on", "be", "or", "if", "me", "tell", "about", "your", "have", "has",
    "please", "consult", "contact", "mg", "authorised", "repairer", "indicates",
    "detected", "soon", "as", "possible", "immediately", "zs", "car",
}


# ---------- 1. The model ----------

def get_llm():
    """Return a chat model based on LLM_PROVIDER. Imports are local so you only need
    the provider you actually use to be reachable. temperature=0 makes answers
    consistent: the same question gets the same answer."""
    if config.LLM_PROVIDER == "fake":
        # Always answers with this text. No network, so tests and CI are fast and free.
        return FakeListChatModel(responses=["Hello! I am a fake model used for testing."])
    if config.LLM_PROVIDER == "openai":
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(model=config.MODEL_NAME, api_key=config.OPENAI_API_KEY, temperature=0)
    from langchain_ollama import ChatOllama
    return ChatOllama(model=config.MODEL_NAME, base_url=config.OLLAMA_BASE_URL, temperature=0)


# ---------- 2. Retrieval (the "R" in RAG) ----------

def load_sections():
    """Read every .md file in knowledge/ and split it into sections on '## ' headings."""
    sections = []
    for path in sorted(glob.glob(os.path.join(config.KNOWLEDGE_FOLDER, "*.md"))):
        with open(path, encoding="utf-8") as f:
            text = re.sub(r"<!--.*?-->", "", f.read(), flags=re.DOTALL)  # drop comments
        for chunk in text.split("\n## ")[1:]:
            sections.append("## " + chunk.strip())
    return sections


def words(text):
    """Lower-case words of 2+ letters, minus stop words."""
    return {w for w in re.findall(r"[a-z0-9]+", text.lower()) if len(w) > 1} - STOP_WORDS


def retrieve(question, top_k=3):
    """Return the sections sharing the most words with the question.
    Real projects use embeddings + a vector database; word overlap shows the same idea
    with zero extra moving parts."""
    question_words = words(question)
    scored = [(len(question_words & words(s)), s) for s in SECTIONS]
    best = sorted([pair for pair in scored if pair[0] > 0], key=lambda p: p[0], reverse=True)
    return [section for _, section in best[:top_k]]


# ---------- 3. The chains ----------

def build_topic_chain():
    """prompt -> model -> plain string, answering only 'yes' or 'no'."""
    names = ", ".join(section.splitlines()[0][3:] for section in SECTIONS)  # the headings
    prompt = ChatPromptTemplate.from_messages(
        [("system", TOPIC_CHECK_PROMPT)] + TOPIC_CHECK_EXAMPLES + [("human", "{input}")]
    ).partial(names=names)  # fill {names} once, now
    return prompt | get_llm() | StrOutputParser()


def build_answer_chain():
    """prompt -> model -> plain string. The '|' operator pipes one step into the next."""
    prompt = ChatPromptTemplate.from_messages([
        ("system", ANSWER_PROMPT),
        MessagesPlaceholder("history"),  # earlier turns of the conversation go here
        ("human", "{input}"),
    ])
    return prompt | get_llm() | StrOutputParser()


# Built once when the server starts, then reused for every request.
SECTIONS = load_sections()
TOPIC_CHAIN = build_topic_chain()
ANSWER_CHAIN = build_answer_chain()


def is_on_topic(question):
    """Guard 2: ask the model a simple yes/no question about the user's question."""
    if config.LLM_PROVIDER == "fake":
        return True  # the fake model can't judge anything; tests cover guard 1 instead
    verdict = TOPIC_CHAIN.invoke({"input": question})
    return verdict.strip().lower().startswith("yes")


def to_langchain_messages(history):
    """Turn [{"role": "user"|"assistant", "content": "..."}] into LangChain message objects."""
    messages = []
    for item in history:
        if item.get("role") == "user":
            messages.append(HumanMessage(content=item.get("content", "")))
        elif item.get("role") == "assistant":
            messages.append(AIMessage(content=item.get("content", "")))
    return messages


def ask(message: str, history: list[dict]) -> str:
    """Answer one message, or refuse if it isn't about our knowledge base.

    The browser sends the WHOLE conversation (history) with every request, so the
    server remembers nothing between requests: it is "stateless". That keeps
    deployment simple: no database, any gunicorn worker (or any container copy) can
    answer any request, and restarting the container loses nothing important.
    """
    question = message
    notes = retrieve(question)
    if not notes:
        # A follow-up like "what should I do now?" only makes sense together with
        # the previous question, so try once more with both.
        previous = [item.get("content", "") for item in history if item.get("role") == "user"]
        if previous:
            question = previous[-1] + " " + message
            notes = retrieve(question)

    # Guard 1: no note shares a word with the question -> refuse. Certain, instant, free.
    if not notes:
        return REFUSAL

    # Guard 2: words can match by accident ("write a poem about brake pads"), so the
    # model double-checks that this really is a question about a warning message.
    if not is_on_topic(question):
        return REFUSAL

    return ANSWER_CHAIN.invoke({
        "context": "\n\n".join(notes),
        "history": to_langchain_messages(history),
        "input": message,
    })

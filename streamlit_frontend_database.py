import streamlit as st
from langgraph_database_backend import chatbot, retrieve_all_threads
from langchain_core.messages import HumanMessage
import uuid

# **************************************** Utility Functions *************************

def generate_thread_id():
    thread_id = uuid.uuid4()
    return thread_id

def reset_chat():
    thread_id = generate_thread_id()
    st.session_state['thread_id'] = thread_id
    add_thread(st.session_state['thread_id'])
    st.session_state['message_history'] = []

def add_thread(thread_id):
    if thread_id not in st.session_state['chat_threads']:
        st.session_state['chat_threads'].append(thread_id)

def load_conversation(thread_id):
    state = chatbot.get_state(config={'configurable': {'thread_id': thread_id}})
    return state.values.get('messages', [])

def get_thread_label(thread_id):
    """Load the first human message of a thread to use as its display label."""
    try:
        state = chatbot.get_state(config={'configurable': {'thread_id': thread_id}})
        messages = state.values.get('messages', [])
        for msg in messages:
            if isinstance(msg, HumanMessage):
                first_msg = msg.content.strip()
                # truncate long messages so the sidebar doesn't overflow
                return first_msg[:40] + "..." if len(first_msg) > 40 else first_msg
        return "New Chat"   # fallback if no human message yet
    except Exception:
        return "New Chat"   # fallback if state can't be loaded


# **************************************** Session Setup ******************************

if 'message_history' not in st.session_state:
    st.session_state['message_history'] = []

if 'thread_id' not in st.session_state:
    st.session_state['thread_id'] = generate_thread_id()

if 'chat_threads' not in st.session_state:
    st.session_state['chat_threads'] = retrieve_all_threads()

# cache thread labels so we don't reload them on every rerun
if 'thread_labels' not in st.session_state:
    st.session_state['thread_labels'] = {}

add_thread(st.session_state['thread_id'])


# **************************************** Sidebar UI *********************************

st.sidebar.title('LangGraph Chatbot')

if st.sidebar.button('+ New Chat'):
    reset_chat()

st.sidebar.header('My Conversations')

for thread_id in st.session_state['chat_threads'][::-1]:
    thread_id_str = str(thread_id)

    # only fetch label once per thread, then cache it in session state
    if thread_id_str not in st.session_state['thread_labels']:
        st.session_state['thread_labels'][thread_id_str] = get_thread_label(thread_id)

    display_name = st.session_state['thread_labels'][thread_id_str]

    # highlight the currently active thread
    if thread_id == st.session_state['thread_id']:
        display_name = f"▶ {display_name}"

    if st.sidebar.button(display_name, key=thread_id_str):
        st.session_state['thread_id'] = thread_id
        messages = load_conversation(thread_id)

        temp_messages = []
        for msg in messages:
            role = 'user' if isinstance(msg, HumanMessage) else 'assistant'
            temp_messages.append({'role': role, 'content': msg.content})

        st.session_state['message_history'] = temp_messages


# **************************************** Main UI ************************************

for message in st.session_state['message_history']:
    with st.chat_message(message['role']):
        st.text(message['content'])

user_input = st.chat_input('Type here')

if user_input:

    st.session_state['message_history'].append({'role': 'user', 'content': user_input})
    with st.chat_message('user'):
        st.text(user_input)

    CONFIG = {
        "configurable": {"thread_id": st.session_state["thread_id"]},
        "metadata": {"thread_id": st.session_state["thread_id"]},
        "run_name": "chat_turn",
    }

    with st.chat_message('assistant'):
        ai_message = st.write_stream(
            message_chunk.content for message_chunk, metadata in chatbot.stream(
                {'messages': [HumanMessage(content=user_input)]},
                config=CONFIG,
                stream_mode='messages'
            )
        )

    st.session_state['message_history'].append({'role': 'assistant', 'content': ai_message})

    # update the label for the current thread after the first message is sent
    thread_id_str = str(st.session_state['thread_id'])
    st.session_state['thread_labels'][thread_id_str] = get_thread_label(
        st.session_state['thread_id']
    )
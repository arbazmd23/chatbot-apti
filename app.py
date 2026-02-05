"""
APTI Analytics Chatbot - Streamlit Interface
"""

import streamlit as st
import requests
import json

# API Configuration
API_URL = "https://9ajogyrex2.execute-api.ap-south-1.amazonaws.com/Prod/chat/query"

# Page config
st.set_page_config(
    page_title="APTI Analytics Chatbot",
    page_icon="📊",
    layout="wide"
)

# Initialize session state
if "messages" not in st.session_state:
    st.session_state.messages = []
if "session_id" not in st.session_state:
    st.session_state.session_id = None
if "user_uuid" not in st.session_state:
    st.session_state.user_uuid = ""

# Sidebar
with st.sidebar:
    st.title("Settings")

    # User ID input
    user_uuid = st.text_input(
        "User UUID",
        value=st.session_state.user_uuid,
        placeholder="Enter your user UUID",
        help="Your unique user identifier"
    )

    if user_uuid != st.session_state.user_uuid:
        st.session_state.user_uuid = user_uuid
        # Reset session when user changes
        st.session_state.session_id = None
        st.session_state.messages = []

    st.divider()

    # Session info
    if st.session_state.session_id:
        st.info(f"Session ID: `{st.session_state.session_id[:8]}...`")

    # Clear chat button
    if st.button("Clear Chat", type="secondary"):
        st.session_state.messages = []
        st.session_state.session_id = None
        st.rerun()

    st.divider()

    # Example queries
    st.subheader("Example Queries")
    examples = [
        "Compare my traffic channels",
        "Break down my users by device",
        "What are my top CTAs?",
        "Show me where users drop off",
        "Show my conversion funnel",
        "What's my daily performance?",
    ]
    for example in examples:
        if st.button(example, key=f"ex_{example}", use_container_width=True):
            st.session_state.pending_message = example
            st.rerun()

# Main content
st.title("📊 APTI Analytics Chatbot")

# Check if user UUID is provided
if not st.session_state.user_uuid:
    st.warning("Please enter your User UUID in the sidebar to start chatting.")
    st.stop()

# Display chat messages
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

        # Show data if available (for assistant messages)
        if message["role"] == "assistant" and "data" in message and message["data"]:
            with st.expander("View Data"):
                st.json(message["data"])

# Handle pending message from example buttons
if "pending_message" in st.session_state:
    prompt = st.session_state.pending_message
    del st.session_state.pending_message
else:
    prompt = st.chat_input("Ask about your analytics...")

# Process user input
if prompt:
    # Add user message to chat
    st.session_state.messages.append({"role": "user", "content": prompt})

    # Display user message
    with st.chat_message("user"):
        st.markdown(prompt)

    # Call API
    with st.chat_message("assistant"):
        with st.spinner("Thinking..."):
            try:
                # Prepare request payload
                payload = {
                    "user_uuid": st.session_state.user_uuid,
                    "message": prompt
                }

                # Include session_id if we have one (for multi-turn conversations)
                if st.session_state.session_id:
                    payload["session_id"] = st.session_state.session_id

                # Make API request
                response = requests.post(
                    API_URL,
                    json=payload,
                    headers={"Content-Type": "application/json"},
                    timeout=30
                )

                if response.status_code == 200:
                    result = response.json()

                    # Update session_id
                    st.session_state.session_id = result.get("session_id")

                    # Get the answer
                    answer = result.get("answer", "No response received.")
                    intent = result.get("intent", "unknown")
                    data = result.get("data", {})
                    turns = result.get("conversation_turns", 1)
                    exec_time = result.get("execution_time_ms", 0)

                    # Display the answer
                    st.markdown(answer)

                    # Show metadata
                    col1, col2, col3 = st.columns(3)
                    with col1:
                        st.caption(f"Intent: `{intent}`")
                    with col2:
                        st.caption(f"Turn: {turns}")
                    with col3:
                        st.caption(f"Time: {exec_time}ms")

                    # Show data if available
                    if data:
                        with st.expander("View Data"):
                            st.json(data)

                    # Add to message history
                    st.session_state.messages.append({
                        "role": "assistant",
                        "content": answer,
                        "data": data,
                        "intent": intent
                    })

                else:
                    # Handle error response
                    try:
                        error_data = response.json()
                        error_msg = error_data.get("error", "Unknown error")
                        error_code = error_data.get("error_code", "UNKNOWN")
                    except:
                        error_msg = response.text
                        error_code = f"HTTP_{response.status_code}"

                    st.error(f"**Error ({error_code}):** {error_msg}")

                    st.session_state.messages.append({
                        "role": "assistant",
                        "content": f"Error: {error_msg}",
                        "data": None
                    })

            except requests.exceptions.Timeout:
                st.error("Request timed out. Please try again.")
                st.session_state.messages.append({
                    "role": "assistant",
                    "content": "Error: Request timed out.",
                    "data": None
                })
            except requests.exceptions.RequestException as e:
                st.error(f"Connection error: {str(e)}")
                st.session_state.messages.append({
                    "role": "assistant",
                    "content": f"Error: Connection failed - {str(e)}",
                    "data": None
                })
            except Exception as e:
                st.error(f"Unexpected error: {str(e)}")
                st.session_state.messages.append({
                    "role": "assistant",
                    "content": f"Error: {str(e)}",
                    "data": None
                })

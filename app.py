"""
APTI Analytics Chatbot - Streamlit Interface
"""

import streamlit as st
import requests
import json
import pandas as pd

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
        if st.button(example, key=f"ex_{example}", width='stretch'):
            st.session_state.pending_message = example
            st.rerun()

# ---------------------------------------------------------------------------
# Intent-aware data renderers
# ---------------------------------------------------------------------------

def render_campaign_diagnostic(data):
    """Metric cards + funnel table for a single-campaign deep dive."""
    campaign = data.get("campaign", {})
    if not campaign:
        return

    st.subheader(f"📋 {campaign.get('name', 'Campaign')} — Summary")

    # Row 1: engagement metrics
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Views", f"{campaign.get('total_views', 0):,}")
    c2.metric("Clicks", f"{campaign.get('total_clicks', 0):,}")
    c3.metric("CTR", f"{campaign.get('ctr_percentage', 0):.2f}%")
    c4.metric("Conversion Rate", f"{campaign.get('conversion_rate', 0):.2f}%")

    # Row 2: budget metrics
    b1, b2, b3 = st.columns(3)
    b1.metric("Budget Allocated", f"{campaign.get('budget_allocated', 0):,.2f}")
    b2.metric("Budget Spent", f"{campaign.get('budget_spent', 0):,.2f}")
    b3.metric("Cost per CTA", f"{campaign.get('cost_per_cta', 0):,.2f}")

    # Funnel table
    funnel_rows = [
        ("Visitors", campaign.get("visitors", 0)),
        ("Form Started", campaign.get("form_started", 0)),
        ("Leads", campaign.get("leads", 0)),
        ("Qualified Leads", campaign.get("qualified_leads", 0)),
    ]
    df = pd.DataFrame(funnel_rows, columns=["Funnel Stage", "Count"])
    st.dataframe(df, hide_index=True, width='stretch')


def render_funnel_cards(data, intent):
    """Metric cards for each funnel stage; warning on biggest drop-off."""
    STAGE_ORDER = [
        ("visitors", "Visitors"),
        ("form_started", "Form Started"),
        ("form_submitted", "Form Submitted"),
        ("leads", "Leads"),
        ("qualified_leads", "Qualified Leads"),
        ("activated_users", "Activated"),
    ]

    if intent == "funnel_dropoff_explanation" and data.get("steps"):
        steps = [(s["step"], s["count"]) for s in data["steps"]]
        biggest_drop = data.get("biggest_drop")
    else:
        stages = data.get("funnel_stages", {})
        steps = [(label, stages.get(key, 0)) for key, label in STAGE_ORDER if key in stages]
        biggest_drop = None

    if not steps:
        return

    cols = st.columns(min(len(steps), 3))
    for i, (label, count) in enumerate(steps):
        cols[i % len(cols)].metric(label=label, value=f"{count:,}")

    if biggest_drop:
        st.warning(
            f"Biggest drop-off: **{biggest_drop.get('step', '?')}** — "
            f"only {biggest_drop.get('conversion_from_previous', 0)}% converted from the previous step."
        )


def render_top_performers_table(data):
    """Ranked table of top-performing campaigns."""
    campaigns = data.get("campaigns", [])
    if not campaigns:
        return

    df = pd.DataFrame(campaigns)
    if "name" in df.columns:
        df.rename(columns={"name": "Campaign"}, inplace=True)
    df.insert(0, "Rank", range(1, len(df) + 1))
    st.dataframe(df, hide_index=True, width='stretch')


def render_list_campaigns_table(data):
    """Clean table for listing all user campaigns."""
    campaigns = data.get("campaigns", [])
    if not campaigns:
        return

    df = pd.DataFrame(campaigns)

    # Drop internal ID column if present
    if "id" in df.columns:
        df.drop(columns=["id"], inplace=True)

    # Rename columns for display
    rename_map = {
        "campaign_name": "Campaign",
        "name": "Campaign",
        "status": "Status",
        "views_count": "Views",
        "leads_count": "Leads",
        "created_at": "Created",
    }
    df.rename(columns={k: v for k, v in rename_map.items() if k in df.columns}, inplace=True)

    st.dataframe(df, hide_index=True, width='stretch')


def render_generic_table(data):
    """Fallback: find the first list-of-dicts in data and render as a table."""
    priority_keys = ["campaigns", "channels", "devices", "influencers", "ctas", "periods", "results", "steps", "stages"]

    for key in priority_keys:
        value = data.get(key)
        if isinstance(value, list) and value and isinstance(value[0], dict):
            df = pd.DataFrame(value)
            # Clean column names: underscores → spaces, title case
            df.columns = [col.replace("_", " ").title() for col in df.columns]
            st.dataframe(df, hide_index=True, width='stretch')
            return

    # True fallback: raw JSON
    with st.expander("View Data"):
        st.json(data)


def render_data(data, intent):
    """Router: picks the right renderer based on intent and data shape."""
    if not data:
        return

    if intent == "campaign_diagnostic" and data.get("campaign"):
        render_campaign_diagnostic(data)
        return

    if intent in ("funnel_analysis", "funnel_dropoff_explanation"):
        if data.get("funnel_stages") or data.get("steps"):
            render_funnel_cards(data, intent)
            return

    if intent == "top_performers" and data.get("campaigns"):
        render_top_performers_table(data)
        return

    if intent == "list_campaigns" and data.get("campaigns"):
        render_list_campaigns_table(data)
        return

    # Anything else with tabular data
    render_generic_table(data)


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
            render_data(message["data"], message.get("intent", ""))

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
                        render_data(data, intent)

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

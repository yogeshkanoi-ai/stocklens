"""StockLens AI — Streamlit Chat Application."""

import sys
from pathlib import Path

# Add project root to path so imports work
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import streamlit as st
from src.tools.registry import get_all_tools
from src.llm.chain import run_chain

# --- Page Config ---
st.set_page_config(
    page_title="StockLens AI",
    page_icon="📊",
    layout="wide",
)

# --- Initialize State ---
if "messages" not in st.session_state:
    st.session_state.messages = []
if "tools" not in st.session_state:
    st.session_state.tools = get_all_tools()
if "instructions" not in st.session_state:
    # Store editable instructions per tool
    st.session_state.instructions = {
        name: tool.default_instruction
        for name, tool in st.session_state.tools.items()
    }
if "fetched_context" not in st.session_state:
    st.session_state.fetched_context = {}
if "last_query" not in st.session_state:
    st.session_state.last_query = ""
if "concall_filter" not in st.session_state:
    st.session_state.concall_filter = {"years": None, "quarters": None}
if "tool_citations" not in st.session_state:
    st.session_state.tool_citations = {}

tools = st.session_state.tools

# --- Sidebar ---
with st.sidebar:
    st.title("📊 StockLens AI")
    st.markdown("---")

    # Tool selection
    st.subheader("🔧 Select Tools")
    selected_tools = []
    for name, tool in tools.items():
        if st.checkbox(tool.display_name, value=(name == "screener"), key=f"tool_{name}"):
            selected_tools.append(name)

    st.markdown("---")

    # Stock / query input
    st.subheader("🏢 Stock Input")
    stock_ticker = st.text_input(
        "Ticker (for Screener)",
        value="HDFCBANK",
        placeholder="e.g. HDFCBANK, RELIANCE",
    )
    stock_name = st.text_input(
        "Stock Name (for ValuePickr)",
        value="HDFC Bank",
        placeholder="e.g. HDFC Bank, Reliance",
    )

    st.markdown("---")

    # System instruction editor
    st.subheader("📝 System Instructions")
    if selected_tools:
        instruction_tool = st.selectbox(
            "Edit instruction for:",
            selected_tools,
            format_func=lambda x: tools[x].display_name,
        )

        new_instruction = st.text_area(
            "Instruction",
            value=st.session_state.instructions[instruction_tool],
            height=200,
            key=f"instr_{instruction_tool}",
        )
        st.session_state.instructions[instruction_tool] = new_instruction

        col1, col2 = st.columns(2)
        with col1:
            if st.button("🔄 Reset", key="reset_instr"):
                st.session_state.instructions[instruction_tool] = tools[instruction_tool].default_instruction
                st.rerun()
        with col2:
            st.caption(f"{len(new_instruction)} chars")

    st.markdown("---")

    # Concall-specific options
    if "concall" in selected_tools:
        st.subheader("🎙️ Concall Options")
        
        all_years = ["2026", "2025", "2024", "2023", "2022", "2021"]
        all_quarters = ["1", "2", "3", "4"]
        
        # Initialize session state for year-quarter selection if not exists
        if "concall_year_quarters" not in st.session_state:
            # Default: 2025 and 2026 with all quarters
            st.session_state.concall_year_quarters = {
                "2026": set(all_quarters),
                "2025": set(all_quarters),
            }
        
        st.write("**Select Years & Quarters:**")
        year_quarters = {}
        
        for year in all_years:
            # Use wider columns for better layout
            cols = st.columns([1.5, 0.7, 0.7, 0.7, 0.7])
            
            # Year checkbox in first column
            with cols[0]:
                year_selected = st.checkbox(
                    f"FY{year}",
                    value=year in st.session_state.concall_year_quarters,
                    key=f"year_check_{year}"
                )
            
            if year_selected:
                # Quarter checkboxes for this year
                current_quarters = st.session_state.concall_year_quarters.get(year, set(all_quarters))
                quarters_row = []
                
                for i, quarter in enumerate(all_quarters):
                    with cols[i + 1]:
                        q_selected = st.checkbox(
                            f"Q{quarter}",
                            value=quarter in current_quarters,
                            key=f"quarter_check_{year}_q{quarter}"
                        )
                        if q_selected:
                            quarters_row.append(quarter)
                
                if quarters_row:
                    year_quarters[year] = quarters_row
        
        # Update session state
        st.session_state.concall_year_quarters = {
            year: set(quarters) for year, quarters in year_quarters.items()
        }
        
        # Convert to format expected by tool
        st.session_state.concall_filter = {
            "year_quarters": year_quarters,
        }
        
        # Show selection summary
        if year_quarters:
            summary = []
            for year in sorted(year_quarters.keys(), reverse=True):
                quarters_list = sorted(year_quarters[year], key=lambda x: int(x))
                summary.append(f"FY{year}: Q{', Q'.join(quarters_list)}")
            st.caption(f"📊 Selected: {' | '.join(summary)}")
        else:
            st.caption("⚠️ No quarters selected")
        
        st.markdown("---")
    else:
        st.session_state.concall_filter = {"years": None, "quarters": None}

    # Fetch data button
    if st.button("🔍 Fetch Data", type="primary", disabled=not selected_tools):
        with st.spinner("Fetching data from selected tools..."):
            st.session_state.fetched_context = {}
            st.session_state.tool_citations = {}  # Store citations for each tool
            for tool_name in selected_tools:
                tool = tools[tool_name]
                try:
                    if tool_name == "screener":
                        context = tool.fetch(stock_ticker)
                    elif tool_name == "valuepickr":
                        context = tool.fetch(stock_name)
                    elif tool_name == "concall":
                        # Pass year/quarter filters for concall tool
                        concall_filter = st.session_state.concall_filter
                        year_quarters = concall_filter.get("year_quarters", {})
                        context = tool.fetch(
                            stock_ticker,
                            year_quarters=year_quarters
                        )
                        # Store citations for later display
                        st.session_state.tool_citations[tool_name] = tool.get_last_citations()
                        
                        # Show quarters fetched in success message
                        concall_metadata = tool.get_fetched_metadata()
                        if concall_metadata:
                            fetched_by_year = concall_metadata.get("fetched_by_year", {})
                            quarters_info = " | ".join([
                                f"FY{year}: {', '.join([f'Q{q}' for q in sorted(quarters)])}"
                                for year, quarters in sorted(fetched_by_year.items(), reverse=True)
                            ])
                            st.success(f"✅ {tool.display_name}: {quarters_info} ({len(context):,} chars)")
                        else:
                            st.success(f"✅ {tool.display_name}: fetched ({len(context):,} chars)")
                    else:
                        context = tool.fetch(stock_ticker)
                    
                    if tool_name != "concall":  # concall already has custom message
                        st.session_state.fetched_context[tool_name] = context
                        st.success(f"✅ {tool.display_name}: fetched ({len(context):,} chars)")
                    else:
                        st.session_state.fetched_context[tool_name] = context
                except Exception as e:
                    st.error(f"❌ {tool.display_name}: {e}")

    # Show fetched data stats
    if st.session_state.fetched_context:
        st.markdown("---")
        st.subheader("📦 Fetched Data")
        
        # Show concall quarters summary if available
        if "concall" in st.session_state.fetched_context:
            concall_tool = tools["concall"]
            concall_metadata = concall_tool.get_fetched_metadata()
            if concall_metadata:
                fetched_by_year = concall_metadata.get("fetched_by_year", {})
                if fetched_by_year:
                    quarters_summary = []
                    for year in sorted(fetched_by_year.keys(), reverse=True):
                        quarters = fetched_by_year[year]
                        quarters_str = ", ".join([f"Q{q}" for q in quarters])
                        quarters_summary.append(f"**FY{year}**: {quarters_str}")
                    
                    summary_text = " | ".join(quarters_summary)
                    st.info(f"🎙️ **Concall Quarters Fetched**: {summary_text}")
        
        for tool_name, ctx in st.session_state.fetched_context.items():
            with st.expander(f"{tools[tool_name].display_name} ({len(ctx):,} chars)"):
                st.markdown(
                    f'<div style="max-height:600px;overflow-y:auto;white-space:pre-wrap;'
                    f'font-family:monospace;font-size:12px;background:#f8f8f8;padding:8px;'
                    f'border-radius:4px;">{ctx}</div>',
                    unsafe_allow_html=True,
                )


# --- Main Chat Area ---
st.title("💬 StockLens AI Chat")

if not st.session_state.fetched_context:
    st.info("👈 Select tools, enter a stock ticker/name, and click **Fetch Data** to start.")
    st.markdown("""
    **Quick start:**
    1. Check one or both tools in the sidebar
    2. Enter a stock ticker (for Screener) and/or stock name (for ValuePickr)
    3. Click **Fetch Data** to scrape the data
    4. Ask questions in the chat below!
    """)

# Display chat history
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

# Chat input
if prompt := st.chat_input("Ask about the stock...", disabled=not st.session_state.fetched_context):
    # Add user message
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    # Build combined context from all fetched tools
    combined_context = ""
    combined_instruction = ""
    sources = []

    for tool_name, ctx in st.session_state.fetched_context.items():
        combined_context += f"\n\n{'='*60}\nSOURCE: {tools[tool_name].display_name}\n{'='*60}\n\n{ctx}"
        instruction = st.session_state.instructions.get(tool_name, "")
        if instruction:
            combined_instruction += f"\n\n[For {tools[tool_name].display_name} data]:\n{instruction}"
        sources.append(tools[tool_name].display_name)

    # Build chat history for multi-turn (exclude current message)
    chat_history = []
    for msg in st.session_state.messages[:-1]:  # exclude the just-added user msg
        role = "human" if msg["role"] == "user" else "ai"
        chat_history.append((role, msg["content"]))

    # Call LLM
    with st.chat_message("assistant"):
        with st.spinner("Analyzing..."):
            try:
                response = run_chain(
                    system_instruction=combined_instruction.strip(),
                    context=combined_context,
                    user_question=prompt,
                    chat_history=chat_history if chat_history else None,
                )
                st.markdown(response)
                st.caption(f"Sources: {', '.join(sources)}")
                
                # Display citations if available (especially from concall tool)
                if "concall" in st.session_state.tool_citations and st.session_state.tool_citations["concall"]:
                    citations = st.session_state.tool_citations["concall"]
                    with st.expander("📚 Source Citations", expanded=False):
                        st.markdown("### Concall Transcript Sources")
                        for citation in citations:
                            citation_text = f"""
**[SOURCE_{citation['id']}]** {citation['title']}
- **Year**: {citation['year']}
- **Quarter**: Q{citation['quarter']} ({citation['month']})
- **File**: {citation['file']}
- **Characters**: {citation['char_count']:,}
- **URL**: {citation['url']}
                            """
                            st.markdown(citation_text)
                
                st.session_state.messages.append({"role": "assistant", "content": response})
            except Exception as e:
                error_msg = f"❌ Error from LLM: {e}"
                st.error(error_msg)
                st.session_state.messages.append({"role": "assistant", "content": error_msg})

"""Simple scam message checker page.

Run from the project root:
    streamlit run scam-analyzer/app.py
"""
import streamlit as st

from analyzer import analyze

st.title("Scam message checker")
st.caption("Prototype. It looks for common warning signs and can be fooled. "
           "When in doubt, call your provider on its official number.")

text = st.text_area("Paste the message here", height=150)
if st.button("Check message") and text.strip():
    score, level, reasons = analyze(text)
    {"HIGH": st.error, "MEDIUM": st.warning, "LOW": st.success}[level](
        f"Risk: {level} (score {score})")
    if reasons:
        st.write("Why:")
        for name, points, why in reasons:
            st.write(f"- **{name}** (+{points}): {why}")
    else:
        st.write("No warning signs found. That does not prove the message is safe.")

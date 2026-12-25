import streamlit as st
from rag import ask

st.title("Ausschreibungs-Assistent")
st.caption("Fragen zu 40 öffentlichen IT-Ausschreibungen in Deutschland")

question = st.text_input("Deine Frage", placeholder="Welche Fristen enden im Januar?")

if question:
    with st.spinner("Ich suche ..."):
        text = ask(question)
    st.markdown(text.replace("\n", "  \n"))
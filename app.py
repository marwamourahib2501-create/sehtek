import json
import uuid

import requests
import streamlit as st

API = "https://api.dify.ai/v1"

# COULEURS : changez seulement ces codes
THEMES = {
    "clair": {"fond": "#EEF7FF", "barre": "#DCEEFF", "bulle": "#FFFFFF",
              "texte": "#0B2A4A", "accent": "#1565C0", "sur_accent": "#FFFFFF"},
    "sombre": {"fond": "#171717", "barre": "#202020", "bulle": "#2A2A2A",
               "texte": "#FFFFFF", "accent": "#FF7A66", "sur_accent": "#171717"},
}

MODES = {
    "Simple": "",
    "Philosophique": "Réponds en mode philosophique. ",
    "Podcast": "Réponds comme un épisode de podcast. ",
    "Potins": "Réponds comme des potins gentils entre amies. ",
    "Très facile": "Explique très simplement, comme à un singe fatigué. ",
}

# AMBIANCE par style : icone, titre, couleur en mode clair, couleur en mode sombre
AMBIANCES = {
    "Simple": ("🌿", "Que veux-tu comprendre ?", "#1565C0", "#FF7A66"),
    "Philosophique": ("🏛️", "Réfléchissons ensemble", "#5E35B1", "#B7A6FF"),
    "Podcast": ("🎙️", "Bienvenue dans l'épisode", "#00695C", "#4DD0B1"),
    "Potins": ("💬", "Alors, tu veux les nouvelles ?", "#AD1457", "#FF8AC0"),
    "Très facile": ("🐵", "On y va doucement", "#A04B00", "#FFC15E"),
}

st.set_page_config(page_title="صحتك", page_icon="logo.png.jpeg")

st.session_state.setdefault("messages", [])
st.session_state.setdefault("conversation_id", "")
st.session_state.setdefault("user", str(uuid.uuid4()))

with st.sidebar:
    st.image("logo.png.jpeg", width=110)
    st.title("صحتك")
    sombre = st.toggle("Mode sombre")
    mode = st.radio("Style d'explication", list(MODES))
    if st.button("Nouveau chat", use_container_width=True):
        st.session_state.messages = []
        st.session_state.conversation_id = ""
        st.rerun()
    st.caption("Je ne remplace pas un médecin.")

c = dict(THEMES["sombre" if sombre else "clair"])
icone, titre, accent_clair, accent_sombre = AMBIANCES[mode]
c["accent"] = accent_sombre if sombre else accent_clair

st.markdown(f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Cairo:wght@400;600;700&display=swap');
.stApp, header[data-testid="stHeader"], [data-testid="stBottom"] > div {{ background: {c['fond']}; }}
section[data-testid="stSidebar"] {{ background: {c['barre']}; }}
.stApp, .stApp p, .stApp li, .stApp h1, .stApp h2, .stApp h3, .stApp label,
.stApp textarea, .stApp button {{ font-family: 'Cairo', sans-serif; color: {c['texte']}; }}
[data-testid="stChatMessage"] {{ background: {c['bulle']}; border-radius: 16px;
    border-left: 5px solid {c['accent']}; }}
.stApp h2 {{ color: {c['accent']}; }}
[data-testid="stChatMessage"] p, [data-testid="stChatMessage"] li {{ unicode-bidi: plaintext; }}
[data-testid="stChatInput"] > div, [data-testid="stChatInput"] textarea {{ background: {c['bulle']}; }}
[data-testid="stChatInput"] textarea::placeholder {{ color: {c['texte']}; opacity: .6; }}
.stApp button[kind="secondary"] {{ background: {c['accent']}; border: none; }}
.stApp button[kind="secondary"] p {{ color: {c['sur_accent']}; }}
</style>
""", unsafe_allow_html=True)


def envoyer_fichier(f, headers):
    r = requests.post(f"{API}/files/upload", headers=headers,
                      files={"file": (f.name, f.getvalue(), f.type)},
                      data={"user": st.session_state.user}, timeout=60)
    r.raise_for_status()
    genre = "image" if f.type.startswith("image/") else "document"
    return {"type": genre, "transfer_method": "local_file", "upload_file_id": r.json()["id"]}


def demander(question, fichiers, zone):
    headers = {"Authorization": f"Bearer {st.secrets['DIFY_API_KEY']}"}
    body = {
        "inputs": {},
        "query": question,
        "response_mode": "streaming",
        "conversation_id": st.session_state.conversation_id,
        "user": st.session_state.user,
        "files": [envoyer_fichier(f, headers) for f in fichiers],
    }
    texte = ""
    with requests.post(f"{API}/chat-messages", headers=headers, json=body,
                       stream=True, timeout=120) as r:
        r.raise_for_status()
        for ligne in r.iter_lines():
            if not ligne.startswith(b"data:"):
                continue
            data = json.loads(ligne[5:])
            if data.get("conversation_id"):
                st.session_state.conversation_id = data["conversation_id"]
            event = data.get("event")
            if event == "message":
                texte += data.get("answer", "")
            elif event == "message_replace":
                texte = data.get("answer", "")
            elif event == "error":
                raise RuntimeError(data.get("message", "Erreur Dify"))
            zone.markdown(texte)
    return texte


if not st.session_state.messages:
    st.header(f"{icone} {titre}")

for m in st.session_state.messages:
    with st.chat_message(m["role"]):
        st.markdown(m["content"])

saisie = st.chat_input("Pose ta question ou ajoute un cours",
                       accept_file="multiple",
                       file_type=["png", "jpg", "jpeg", "pdf", "docx", "txt"])

if saisie:
    question = saisie.text or "Analyse ce fichier."
    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(question)
    with st.chat_message("assistant"):
        zone = st.empty()
        try:
            reponse = demander(MODES[mode] + question, saisie.files, zone)
            st.session_state.messages.append({"role": "assistant", "content": reponse})
        except Exception as e:
            st.error(f"Un problème est survenu : {e}")

"""Bloc 2 — Le prototype : une page pour essayer le modèle en direct.

Lancement :  uv run --env-file .env python -m streamlit run bloc2_modele/prototype_streamlit.py
Puis ouvrir http://localhost:8501
(« python -m » permet de trouver le dossier commun/ depuis la racine du projet.)

Streamlit relit ce fichier de haut en bas à chaque clic : pas de route, pas de HTML.
Le prototype ne touche pas au modèle : il appelle l'API du modèle, comme l'application.
"""

import requests
import streamlit as st

from commun.client_api_modele import proposer_des_ministeres

st.set_page_config(page_title="ParlIA · prototype", page_icon="🏛️")
st.title("ParlIA · prototype")
st.write(
    "Écrivez le titre d'une question écrite, et son texte si vous l'avez : "
    "le modèle propose trois ministères."
)

titre = st.text_area(
    "Titre de la question",
    placeholder="Exemple : Fermeture des bureaux de poste en zone rurale",
)
texte = st.text_area(
    "Texte de la question (facultatif)",
    max_chars=10_000,  # la limite de l'API du modèle
    help="Avec le texte, le modèle se trompe moins souvent.",
)

if st.button("Proposer trois ministères"):
    if len(titre.strip()) < 5:
        st.warning("Le titre doit faire au moins 5 caractères.")
    else:
        try:
            propositions = proposer_des_ministeres(titre.strip(), texte.strip())
        except requests.RequestException:
            st.error("L'API du modèle ne répond pas. Est-elle lancée ?")
        else:
            for rang, proposition in enumerate(propositions, start=1):
                st.subheader(f"{rang}. {proposition['perimetre']}")
                st.progress(proposition["score"], text=f"{proposition['score']:.0%}")

"""
title: Spécialistes pro
description: Permet à l'Assistant pro de consulter des assistants spécialisés (sous-agents) qui lisent un dossier complet.
author: banc-ia-foyer
version: 0.2.1
requirements: requests
"""
# Outil Open WebUI (Espace de travail → Outils → +). Les réglages (URL, clés) se font dans les « Valves » de l'outil.
# Principe : l'Assistant pro (modèle généraliste) décide seul d'appeler un spécialiste. Le spécialiste est un second
# appel LLM, via LiteLLM, avec son propre prompt et le TEXTE INTÉGRAL du dossier demandé, servi par le pipeline
# d'ingestion (seules les sources marquées « api: true » et jamais « IA locale uniquement »).
import asyncio
import json

import requests
from pydantic import BaseModel, Field

SPECIALISTES = {
    "appels_offres": {
        "nom": "Spécialiste appels d'offres",
        "prompt": (
            "Tu es un spécialiste des marchés publics français de serrurerie-métallerie. On te transmet le texte "
            "intégral d'un dossier de consultation (et éventuellement les documents de l'entreprise) puis une demande. "
            "Règles : appuie-toi uniquement sur ces textes pour les faits ; cite la pièce et l'article ; recopie dates, "
            "montants et quantités à l'identique ; un avis rectificatif, un avenant ou une réponse aux questions PRIME "
            "sur la pièce d'origine, signale ce qui a changé ; pour un planning, pars de la date limite de remise et "
            "remonte avec une marge ; sépare ce qui vient du dossier, ce que tu déduis et ce qu'il faut vérifier ; "
            "signale les pièces manquantes. Réponds en français, de façon structurée. Réponds PRÉCISÉMENT à la demande : "
            "ne fais une analyse complète du dossier que si elle est demandée, et limite-toi sinon à ce qui sert la "
            "demande (avec les points de vigilance qui la concernent)."),
    },
}


class Tools:
    class Valves(BaseModel):
        pipeline_url: str = Field("http://192.168.1.115:8099", description="Page d'état du pipeline d'ingestion")
        pipeline_token: str = Field("", description="Valeur de PIPELINE_API_TOKEN (fichier .env du CT 115)")
        litellm_url: str = Field("http://192.168.1.115:4000/v1", description="Passerelle LiteLLM")
        litellm_key: str = Field("", description="Clé virtuelle LiteLLM « sous-agents »")
        modele: str = Field("claude-sonnet", description="Modèle LiteLLM utilisé par les spécialistes")
        source_affaires: str = Field("pro_ao", description="Source du pipeline qui contient les appels d'offres")
        source_commun: str = Field("pro_commun", description="Source des documents de l'entreprise (vide = aucune)")

    def __init__(self):
        self.valves = self.Valves()

    def _get(self, chemin: str, **params):
        r = requests.get(f"{self.valves.pipeline_url.rstrip('/')}{chemin}", params=params, timeout=30,
                         headers={"Authorization": f"Bearer {self.valves.pipeline_token}"})
        return r

    async def lister_affaires(self, __event_emitter__=None) -> str:
        """
        Liste les dossiers d'appels d'offres (affaires) disponibles, avec leur nombre de documents.
        À appeler quand l'utilisateur parle d'un appel d'offres, d'une consultation ou d'un DCE sans nommer
        précisément l'affaire, ou pour savoir quelles affaires existent.
        """
        r = await asyncio.to_thread(self._get, "/api/affaires")
        if r.status_code != 200:
            return f"Liste des affaires indisponible (erreur {r.status_code}). Dis-le simplement à l'utilisateur."
        lignes = [f"- {a['affaire']} ({a['documents']} document(s))" for a in r.json()
                  if a["source"] == self.valves.source_affaires and a["affaire"]]
        return "Affaires disponibles :\n" + ("\n".join(lignes) or "aucune pour l'instant")

    async def consulter_specialiste_appels_offres(self, demande: str, affaire: str,
                                                  __event_emitter__=None) -> str:
        """
        Confie une demande sur un appel d'offres public à l'assistant spécialisé, qui lit TOUT le dossier de l'affaire
        (règlement, CCTP, CCAP, DPGF, avis rectificatifs, courriels) plus les documents de l'entreprise.
        À utiliser pour : analyse de DCE, rétroplanning, pièces à fournir, points de vigilance, mémoire technique,
        questions à poser à l'acheteur, aide au chiffrage. Ne pas l'utiliser pour une question générale.
        :param demande: La demande complète et autonome à transmettre au spécialiste (il ne voit pas la conversation).
        :param affaire: Le nom exact de l'affaire, tel que renvoyé par lister_affaires.
        """
        async def statut(t, fini=False):
            if __event_emitter__:
                await __event_emitter__({"type": "status", "data": {"description": t, "done": fini}})

        await statut(f"Lecture du dossier « {affaire} »…")
        r = await asyncio.to_thread(self._get, "/api/texte", source=self.valves.source_affaires, affaire=affaire)
        if r.status_code == 404:
            return f"Affaire « {affaire} » introuvable. Appelle lister_affaires pour avoir les noms exacts."
        if r.status_code != 200:
            return f"Dossier indisponible (erreur {r.status_code})."
        dossier = r.text
        if self.valves.source_commun:
            c = await asyncio.to_thread(self._get, "/api/texte", source=self.valves.source_commun)
            if c.status_code == 200:
                dossier += "\n\n# DOCUMENTS DE L'ENTREPRISE\n\n" + c.text
        spec = SPECIALISTES["appels_offres"]
        await statut(f"{spec['nom']} : analyse en cours ({len(dossier) // 1000} k caractères)…")

        def appeler():
            return requests.post(f"{self.valves.litellm_url.rstrip('/')}/chat/completions", timeout=600,
                                 headers={"Authorization": f"Bearer {self.valves.litellm_key}"},
                                 json={"model": self.valves.modele, "temperature": 0.2, "messages": [
                                     {"role": "system", "content": spec["prompt"]},
                                     {"role": "user", "content": f"DOSSIER :\n\n{dossier}\n\n---\n\nDEMANDE : {demande}"}]})
        rep = await asyncio.to_thread(appeler)
        if rep.status_code != 200:
            await statut("Spécialiste indisponible", True)
            return f"Le spécialiste n'a pas pu répondre (erreur {rep.status_code} : {rep.text[:200]})."
        analyse = rep.json()["choices"][0]["message"]["content"]
        titre = f"Analyse du {spec['nom'].lower()} – {affaire}"
        if __event_emitter__:
            # l'analyse complète s'affiche comme source cliquable : l'assistant n'a pas à la recopier (gain de temps)
            await __event_emitter__({"type": "source", "data": {
                "source": {"name": titre, "id": titre}, "document": [analyse],
                "metadata": [{"source": titre, "name": titre}]}})
        await statut(f"{spec['nom']} : réponse reçue", True)
        return (f"Réponse du {spec['nom']} (dossier « {affaire} »). L'utilisateur voit déjà l'analyse COMPLÈTE "
                f"dans la source « {titre} » sous ta réponse : ne la recopie pas. Réponds directement à sa demande "
                "en 15 lignes maximum (l'essentiel, les dates et chiffres clés, les points à vérifier) et termine par "
                f"« Le détail complet est dans la source « {titre} » ci-dessous. »\n\n" + analyse)

# Open WebUI : outil « Spécialistes pro » (sous-agents)

L'**Assistant pro** (généraliste) peut confier une demande à un **assistant spécialisé** qui lit le texte intégral
d'un dossier. Le spécialiste est un second appel LLM (via LiteLLM) avec son propre prompt ; le dossier est servi par le
pipeline d'ingestion (`/api/texte`), uniquement pour les sources marquées `api: true` et jamais pour celles marquées
`niveau: local`.

```mermaid
sequenceDiagram
  participant U as Utilisateur
  participant A as Assistant pro (Sonnet)
  participant T as Outil Spécialistes pro
  participant P as Pipeline (API)
  participant S as Spécialiste AO (Sonnet)
  U->>A: « Fais le rétroplanning du gymnase »
  A->>T: lister_affaires()
  T->>P: GET /api/affaires
  A->>T: consulter_specialiste_appels_offres(demande, affaire)
  T->>P: GET /api/texte?source=pro_ao&affaire=…
  T->>S: prompt spécialiste + dossier complet + demande
  S-->>A: analyse sourcée
  A-->>U: réponse
```

## Installation

1. **Espace de travail → Outils → +**, coller `outil_specialistes.py`, enregistrer.
2. Roue dentée (**Valves**) : `pipeline_token` (= `PIPELINE_API_TOKEN`), `litellm_key` (clé virtuelle dédiée).
3. Dans le modèle **Assistant pro** : cocher l'outil **Spécialistes pro** ; **Function Calling** sur *Native*.

Ajouter un spécialiste : une entrée dans `SPECIALISTES` et une méthode `consulter_specialiste_…`.

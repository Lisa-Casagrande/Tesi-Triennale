# Analisi comparativa delle tecnologie ETL e sviluppo di una piattaforma di integrazione dati

*Comparative analysis of ETL technologies and development of a data integration platform*

Tesi di Laurea in Informatica — Università degli Studi di Padova, Dipartimento di Matematica "Tullio Levi-Civita"

Anno accademico 2025/2026

| Ruolo | Nome |
|---|---|
| Laureanda | Lisa Casagrande |
| Relatrice | Prof.ssa Ombretta Gaggi |
| Azienda ospitante | Sinesy S.r.l. |

## 📄 Leggi la tesi

- **Pubblicazione ufficiale (UNITESI, accesso aperto):** [thesis.unipd.it/handle/20.500.12608/111040](https://thesis.unipd.it/handle/20.500.12608/111040)
- **PDF in questo repository:** [thesis.pdf](thesis.pdf)

## Sommario

La tesi descrive il lavoro svolto durante un tirocinio di circa 300 ore presso Sinesy S.r.l.
Il contesto è **Fourwayshop**, la suite gestionale per il settore retail sviluppata dall'azienda. La suite deve acquisire i dati eterogenei forniti dai clienti, validarli, trasformarli e integrarli nei sistemi aziendali.

Il lavoro si articola in tre fasi:

1. **Analisi comparativa** di sedici strumenti di integrazione e orchestrazione dei dati (ETL/ELT). Per le soluzioni più promettenti (Apache Airflow, Google Cloud Composer, Google Cloud Data Fusion, Apache NiFi, Qlik, n8n) è stato realizzato un Proof of Concept su un caso d'uso reale.
2. **Progettazione e sviluppo** di una piattaforma di integrazione dati *cloud-native* e *multi-tenant* basata sulla soluzione scelta. Comprende pipeline di normalizzazione, validazione e caricamento, oltre a un'interfaccia web per monitorare le esecuzioni e correggere gli errori.
3. **Uso dell'intelligenza artificiale** per il *data cleaning* e per la mappatura automatica delle colonne dei file in ingresso.

**Tecnologie principali:** TypeScript, Node.js, Express, React, Vite, n8n, PostgreSQL, Redis, Docker, Firebase Authentication, Google Cloud (Cloud Run, Cloud SQL, Cloud Storage), Gemini

## Indice

1. Introduzione
2. Contesto tecnologico e architetturale
3. Analisi dei requisiti
4. Analisi comparativa
5. Tecnologie del progetto
6. Progettazione
7. Sviluppo
8. Conclusioni

Glossario · Sitografia · Ringraziamenti

## Compilazione

Serve una distribuzione LaTeX (MiKTeX o TeX Live) con `latexmk`, `biber`, `makeglossaries` (richiede Perl) e Python con `Pygments` (usato da `minted`).

Dalla root del repository:

```bash
latexmk
```

### Glossario
Lo script `auto_gls.py` inserisce `\gls{}` alla prima occorrenza di ogni termine definito in [references/glossary_acronyms.tex](references/glossary_acronyms.tex) e rimuove i riferimenti a voci non più esistenti:

```bash
python auto_gls.py
```

## Crediti
Il layout deriva dal template per tesi UNIPD [Thesis-template del gruppo FIUP](https://github.com/FIUP/Thesis-template).

Il template è distribuito con licenza MIT: la nota di copyright originale è in [LICENSE-template](LICENSE-template).

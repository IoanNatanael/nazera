# NEXUS v0.10 + AML v1.0 (IMP-005) — Pornire și utilizare

## Pornire
- `START_NEXUS_10.bat` (aplicația principală, PySide6). Cerințe: `pip install PySide6 psutil`, Ollama pornit local.
- Revenire: `START_NEXUS_09.bat` (UI vechi Tkinter; folosește aceleași date separate).

## Date utilizator (separate de aplicație)
- Implicit: `%LOCALAPPDATA%\NEXUS\` (`orchestrator-data`, `handoff-data`, `aml-data`). Se poate schimba cu variabila `NEXUS_USER_DATA_DIR`.
- La prima pornire, bazele SQLite existente din folderul aplicației sunt copiate (SQLite backup API, cu verificare de integritate) în noul director. Copiile vechi NU se șterg.
- Backup făcut înainte de modificări: `%LOCALAPPDATA%\NEXUS\backups\backup-pre-aml-004-20261210-002920\` (cu `BACKUP_MANIFEST.json`, SHA-256).
- Actualizările viitoare ale aplicației nu ating datele din `%LOCALAPPDATA%\NEXUS`.

## Ce s-a adăugat
- Model implicit `gemma4:e4b`; alternativ `qwen3.5:4b`; specialist `ministral-3:8b` (Setări → Agent local și Ollama).
- AML Generic cu context progresiv (L0/L1/L2), checkpointuri persistente, dovezi cu SHA-256, verificare deterministă, detectarea blocajelor.
- Respingerea finalizării premature (fără dovezi din instrumente) și a hashurilor SHA-256 neconfirmate de dovezi.
- Propuneri de transfer între modele: apar în Inspector ca buton „Transfer → model”. Nu se execută fără apăsarea explicită a operatorului.
- Mandate noi: Misiuni → Acțiuni → „Mandat nou…”. Implicit NU se aprobă automat.
- Bara de sus: indicator AML (model activ, nivel context, transferuri în așteptare). Telemetrie: rând „AML v1.0”.

## Limitări
- Permisiunile reale rămân cele existente (sandbox din Setări); AML nu adaugă acces. Calea sintetică AML folosește doar instrumente `mock_*`.
- Verificarea deterministă a agentului local acoperă dovezi și SHA-256; nu validează semantic orice afirmație liberă din text.
- Calificarea live a fost limitată la 2 misiuni sintetice (gemma4:e4b); modelele alternativ/specialist nu au fost re-testate în NEXUS.
- Transferul de fișiere ZIP către conversațiile ChatGPT rămâne asistat manual (nemodificat).

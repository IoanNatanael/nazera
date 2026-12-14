NEXUS — Coordinator Auto-Sync Patch (0.9.23)

INSTALARE (Windows)
1. Oprește Autopilot și închide NEXUS.
2. Extrage arhiva NEXUS_0.9.23_Coordinator_AutoSync_PATCH.zip DIRECT în folderul nexus-v0.1 (cu suprascriere pe nexus_orchestrator.py).
   Notă: nu modifică extensia browserului și nu conține baze de date; datele din %LOCALAPPDATA%\NEXUS rămân intacte.
3. Pornește START_NEXUS_10.bat și activează Autopilot.

CE REZOLVĂ
Când nu există misiuni active în coadă, motorul nu mai rămâne blocat tăcut în STANDBY, ci trimite automat o notificare scurtă (SYNC-...) către Coordonator (cu protecție strictă anti-buclă: maximum 1 notificare per incident/serie):
1. Misiuni lipsă din registru (pending_missing, ex. M-046): anunță Coordonatorul exact ce ID-uri lipsesc din SQLite, include ultimele misiuni finalizate pentru context și cere emiterea lor completă în câmpul "missions": [...].
2. Răspuns fără JSON valid / decizie contradictorie (UNCERTAIN): explică eroarea de interpretare și cere re-emiterea deciziei în JSON valid.
3. Misiuni deja înregistrate/finalizate (ALREADY_REGISTERED cu 0 misiuni active): anunță Coordonatorul că ID-urile anterioare sunt deja finalizate și cere următorul set cu ID-uri noi sau ROADMAP_COMPLET.
4. Blocaj de transfer artefact eliminat: păstrează blocker/next_mission în receipt și reverifică prin ArtifactStore numele, dimensiunea, SHA-256, destinatarul și fișierul. Când artefactul este DELIVERED_VERIFIED, cere o nouă decizie contextuală; nu reîncearcă și nu importă next_mission ca mandat.
5. Receipt-uri vechi fără metadata blocker: poate corela un rezultat istoric BLOCKED_ARTIFACT_TRANSFER cu artefactul din ArtifactStore doar dacă promptul misiunii păstrează fingerprint-ul complet și cauza este menționată în decizia BLOCKED.

PROTECȚII PĂSTRATE
- Nu importă niciodată automat misiuni din pending_missions și nu inventează misiuni.
- Nu trimite notificări automate când Coordonatorul a cerut explicit STANDBY curat, BLOCKED_REQUIRES_OPERATOR sau ROADMAP_COMPLET.
- Maximum 1 notificare automată per incident (streak=1), resetată doar când Coordonatorul emite o misiune nouă validă, o decizie curată sau la comanda explicită a operatorului.
- Poate fi dezactivat oricând din setări (cheia SQLite auto_sync_coordinator='0').
- Cu auto_sync_coordinator='0', schimbarea verificată este semnalizată local, iar cererea contextuală se trimite numai după acțiunea manuală existentă „Întreabă Coordonatorul”.
- Automatic_retry=false rămâne respectat: mesajul cere o nouă decizie, nu execută/reia misiunea; fiecare artefact/blocaj verificat produce cel mult o cerere automată.

VALIDARE
- 138/138 teste Python PASS (inclusiv 5 teste noi în test_coordinator_autosync_0923.py + toate suitele de regresie existente).
- Regresie blocker/artefact: receipt nou și legacy, fingerprint artefact cu artifact_id diferit, notificare unică, auto-sync dezactivat și cale de cerere manuală; fără creare de misiuni.

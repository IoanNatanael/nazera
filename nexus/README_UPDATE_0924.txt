NEXUS — Dynamic Agent Status Bar Popup Fix (0.9.24)

PROBLEMA REZOLVATĂ
Chip-ul de agent (ex. Coordonator · WAITING) apărea uneori ca o fereastră popup separată în Windows cu bară de titlu și buton X.
Cauza: în nexus_ui/agent_status_bar.py, refresh() apela w.setParent(None) pe chip-urile din cache, apoi chip.setVisible(True) ÎNAINTE de self.row_lay.addWidget(chip). În Qt/PySide6, apelul show()/setVisible(True) pe un widget fără părinte îl promovează automat la fereastră top-level separată.

CE S-A SCHIMBAT
- Eliminat complet setParent(None) din refresh(); chip-urile ascunse rămân copii ai row_wrap și sunt doar ascunse (hide()).
- Separatorii QFrame sunt creați direct cu părintele self.row_wrap.
- Ordine strictă: self.row_lay.addWidget(chip) ÎNAINTE de chip.show(), protejat cu setUpdatesEnabled(False/True) pentru zero flicker.

INSTALARE
1. Oprește Autopilot și închide NEXUS.
2. Extrage NEXUS_0.9.24_StatusBar_Popup_Fix_PATCH.zip direct în folderul nexus-v0.1 (suprascrie nexus_ui/agent_status_bar.py).
3. Pornește START_NEXUS_10.bat.

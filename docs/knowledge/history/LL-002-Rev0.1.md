# NAZERA — Lessons Learned from NEXUS
## LL-002 — Operational Lessons

Revizia 0.1 | 12 decembrie 2026 | Draft în acumulare

### LL-002-A — End-to-End Artifact Delivery Integrity

**Statut:** consolidare operațională a LL-001-L și P14 (LL-001 Rev. 1.1), nu principiu nou. Dovezile individuale ale incidentelor de transfer urmează să fie reconciliate în INCIDENT_REGISTER.md. Nu se declară rezolvarea niciunui incident.

Un artefact nu este livrat doar pentru că agentul declară că l-a generat, pentru că browserul l-a descărcat sau pentru că există o înregistrare în baza de date. Livrarea este completă atunci când destinatarul dispune efectiv de artefactul corect, cu identitatea și integritatea verificate și recepția confirmată.

```text
Artefact generat
       ↓
Artefact descărcat
       ↓
Artefact salvat
       ↓
Integritate verificată
       ↓
Artefact disponibil destinatarului
       ↓
Livrare confirmată
```

Fiecare etapă necesită dovadă proprie. Pentru generarea locală, descărcarea poate fi neaplicabilă, explicit. Un link vizibil nu demonstrează accesul; un SHA-256 calculat la destinație fără o referință adecvată nu demonstrează identitatea la sursă. Livrarea nu echivalează cu acceptarea tehnică.

### Fișă minimă pentru consemnarea unui transfer (doar când este relevantă)

| Etapă | Dovadă posibilă |
|---|---|
| Generare | Identitate, misiune, versiune și proveniență a artefactului |
| Descărcare | Confirmarea transferului sau N/A justificat |
| Salvare | Existență și persistență la locația autorizată |
| Integritate | Dimensiune și digest verificat față de referință adecvată |
| Disponibilitate | Acces efectiv pentru destinatarul autorizat |
| Livrare | Recepție confirmată a artefactului cu aceeași identitate |

Se consemnează ultima etapă confirmată, etapa necunoscută sau eșuată și acțiunea minimă de recuperare. Preferă recuperarea artefactului existent; nu repeta misiunea fără justificare și nu extinde permisiunile. Verifică efectul la destinatar și păstrează starea de incertitudine dacă nu există confirmare.

Acesta este un model documentar de dovezi, nu o cerință pentru un motor, servicii sau mecanisme noi. Reutilizează mecanismele existente acolo unde sunt suficiente.

### Legături și dovezi

- Referință de bază: LL-001 Rev. 1.1, LL-001-L și P14; legături suplimentare P4, P5, P6, P10, P12 și P13.
- Mandatul operatorului din 12 decembrie 2026 cere conservarea acestei lecții în LL-002.
- Dosare INC și dovezi concrete: în așteptarea reconcilierii. Nu sunt atribuite aici rezultate sau cauze individuale.

### Istoric

- 0.1 — 2026-12-12: conservarea lecției LL-002-A, cu legătură explicită la P14; fără modificare LL-001.

Learning OFF. Restricted. Free-only.

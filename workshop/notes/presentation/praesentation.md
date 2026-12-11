---
marp: true
paginate: true
size: 16:9
style: |
  section { font-family: "Libre Franklin", "DejaVu Sans", "Helvetica Neue", Arial, sans-serif; color: #222222; font-size: 24px; padding: 36px 56px; }
  h1 { font-size: 34px; color: #222222; margin: 0 0 0.25em 0; }
  ul { margin: 0.3em 0; }
  img[alt~="center"] { display: block; margin: 0 auto; }
  .cap { font-size: 17px; color: #666666; text-align: center; margin-top: 0.2em; }
  .flip { display: grid; grid-template-columns: 1fr 1fr; gap: 6px 24px; justify-items: center; }
  .flip p { margin: 0; font-size: 16px; color: #444444; text-align: center; }
---

# Backcast Deutschland 2025 – Gruppe g03

![h:390 center](../status.png)

- Zwei Menschen (u05, u06), ein Haufen KI-Agenten, ein Modell: Day-ahead-Preis und TSO-Abregelung 2025
- Training: 6.–12. Januar und 23.–29. Juni 2025 – Test: 15.–21. September (bewerten nur die Organisatoren)
- Referenz jetzt: zusammengeführte Version (6b + 4.5a/4.5b + 7a + 6d) – Abgabe für die Testwoche steht

---

# Spielregeln

![h:340 center](../status_history/status_0_baseline.png)

<p class="cap">Ausgangspunkt: Baseline mit leerem calibrate()</p>

- Jede Änderung braucht einen Grund, der für **jede** Woche 2025 gilt – Regel vor dem Lauf festlegen
- Test-Woche tabu: keine beobachteten Daten vom 15.–21.9., nur was vor der Auktion bekannt war
- „Getestet, nicht übernommen“ ist ein gültiges Ergebnis

---

# Wind: zu offshore-optimistisch

![h:470 center](../steps/compare.png)

- Offshore an echte Parkstandorte, Wake-Verluste: Kapazitätsfaktor 0,48 → 0,32
- Onshore-Kurve wieder rausgeflogen: gefittet auf Messwerten, denen die Abregelung fehlt

---

# Daumenkino: ein Tag Kalibrierung

<div class="flip">

![h:250](../status_history/status_0_baseline.png)

![h:250](../status_history/status_2_wp1-wp2_324c60f.png)

<p>Baseline</p>

<p>+ Wind, Brennstoff- und CO2-Preise 2025</p>

![h:250](../status_history/status_3_nordic-reference_afbe3a7.png)

![h:250](../status.png)

<p>+ Norwegen/Schweden mit Wasserwert</p>

<p>+ Fleet, Netz, EEG-Gebote, REMIT (Referenz heute)</p>

</div>

---

# Score-Verlauf: es geht (meistens) bergab

![w:1150 center](score_progression.png)

- Preis-MAE: Januar 22,2 → 17,3, Juni 18,7 → 20,0 EUR/MWh (Juni: hartnäckig)
- Abregelung: Januar 20,4 → 5,3, Juni 72,5 → 16,1 GWh/Tag
- Den großen Sprung macht der Netzlauf (4.5), nicht der Markt

---

# Redispatch wie im echten Leben

![h:370 center](../grid/wp45_overview_curtailment_daily.png)

- Netzlauf behält die Handelspositionen aus dem Markt (4.5a)
- Wind und PV werden zuletzt abgeregelt, zum TSO-Kalkulationspreis 325,8 EUR/MWh (4.5b)
- Leitungsgrenzen geprüft: kein Fehler gefunden, der Hebel war die Redispatch-Logik

---

# Strompreis unter null – das Modell traut sich nur bis −2,8

![h:420 center](../price/negbids/price_hourly.png)

- EEG-Gebotsverhalten von Wind und PV (7a): Festvergütung, Marktprämie, §51
- Juni: 11 von 32 negativen Stunden getroffen, aber viel zu flach

---

# Das Team hinter dem Modell

![h:420 center](agent_structure.png)

- Pro Thema ein Agent im eigenen git-Worktree; eine gemeinsame Rechen-Warteschlange
- Board, Handoff-Notizen und `EXCHANGE.md` halten Menschen und Agenten synchron
- Push nach `origin` nur mit OK des Menschen – nie force-push

---

# Was nicht geklappt hat

![h:380 center](../steps/6c-unit-commitment/compare_6b_6c.png)

- Unit Commitment (6c): dreifache Rechenzeit, null Preiswirkung
- Rebuild-Falle: ein harmloser Checkout, 15 Minuten Workflow-Neubau für alle in der Queue
- Ein Agent ging pleite (Credit-Fehler) – zum Glück stehen Ziel und Stand im Board und in Handoffs

---

# Jagd auf die Preisspitzen: drei Agenten, ein Täter

![h:380 center](peaks_7c.png)

- Deutsche Gaskraftwerke (7b): kommen in der Spitze gar nicht dran – der Preis wird importiert
- Speicher (7c): Schluchsee hatte 100 statt 10 GWh – korrigiert, Spitze bleibt trotzdem flach
- Grenzen (7d): greifen nicht; Täter ist das zu billige Ausland (Wasserwerte, Nachbar-Kraftwerke)

---

# Die Abgabe: September, made by model

![h:400 center](../test_week/test_week_prediction.png)

- Drei Zeitreihen im Git (`workshop/submission/`): Januar, Juni, September – frisch gerechnet 14:22 UTC
- September: Ø 53,2 EUR/MWh, TSO-Abregelung 315 GWh – Note gibt es von den Organisatoren
- Beobachtete Septemberdaten: nie angefasst (Ehrenwort, und im Board dokumentiert)

---

# Offene Punkte

![h:360 center](../grid/wp45_overview_curtailment_hourly.png)

- Juni 26.–28.: Modell regelt zu viel ab; Juni-Abende zu billig
- Preisspitzen zu niedrig (~116 / ~98 statt 165 / 247 EUR/MWh): Hebel sind Wasserwerte und Nachbar-Kraftwerke (6e/6f)
- Negative Preise zu flach; Nachbarn bieten ihre Erneuerbaren noch bei 0
- Erledigt: 6d drin, alle drei Wochen abgegeben; 7b/7c physikalisch richtig, aber (noch) nicht übernommen

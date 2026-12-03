# Technischer Anhang

Historische Commit-IDs beziehen sich auf das separat aufbewahrte, nicht öffentliche Entwicklungsarchiv, nicht auf die Git-Historie dieser Veröffentlichung. Historische Prüfungen sind keine neue Prüfung des aktuellen Stands. Die vollständigen älteren Replikationsdateien stehen LeserInnen nicht zur Verfügung; die aggregierten Ergebnisse und ausführbaren Studienprogramme sind im Repository enthalten. Zur [Methodik](METHODIK.md), zum [Studienarchiv](STUDIENARCHIV.md) und zur [Reproduktion](REPRODUKTION.md).

## Referenzdateien der Studienausführung

Die aggregierten Ergebnisse stehen im Studienarchiv. Die vollständigen CSV-Dateien sind separat archiviert und mit dem Studiencode regenerierbar; sie werden nicht in die historische Demo übernommen. SHA-256 der lokal ausgeführten Studienausgaben (separate Ausgabeordner):

| Datei | SHA-256 |
|---|---|
| confirm6500/runs.csv | `2b23bef50e21bf80eb37cd2d1c9f39d64886428432e8bb38da8baf5751a492de` |
| confirm6500/summary.csv | `56adcac6c0cdbe72fdfa04a05d73d00d8a89ce4c072aadc319f93f0c81c7d946` |
| confirm6500/recovery.csv | `6aee923f2de5b07ddfd5a249a05dffc47564fbcb995247c9a5b19e996e08478f` |
| confirm6500/recovery_summary.csv | `f90d83152da6fa86fc23d56e23dbbf40d179db567513d73186e0fa295095385c` |
| confirm6500/bootstrap.csv | `b3fe4fc0e48609846723d179bb7664ed800e9652a40ef22468cfa7185fb4f889` |
| confirm6500/bootstrap_intervals.csv | `a31f673922a1fe01ea63a480d835c186b2d8bff19d72e881792d0da42b976f53` |
| confirm25000/runs.csv | `89dff8f5327612ff5896b7bd88f4c50f4dd20e52a50b6cf65dda5b170907af39` |
| confirm25000/summary.csv | `e533780dd0022d4ba03aa81700162bedbbc602e8b6d77478b3818cf9574404a4` |
| confirm25000/recovery.csv | `835fb2bf0573b189c8c0af91be84014ae400e2d3adc9e79a0cbef31a11c1f77e` |
| confirm25000/recovery_summary.csv | `769a08c89806e85c5625e06d841fbfc35dff5cd888a5711c6858af6254b20af2` |
| confirm100000/runs.csv | `7beba36cbef7b34bae275206bc91cd294690d469ce707309ec09faa924618bed` |
| confirm100000/summary.csv | `a2690889f5806913164886f5435769d7aae3a70164d7a522dc2782bb401541ee` |
| confirm100000/recovery.csv | `5c6139731416f77c3b49b9cb1a29071d9a977ac7fb0dfe39a6338939edc0902b` |
| confirm100000/recovery_summary.csv | `5e02995b5a897f30bdc9940322cc625e3aff18c67a0176ec67e002f1e0a7620c` |

Die Hashes belegen Integrität der konkreten Ausgaben, nicht plattformübergreifende Byte-Reproduzierbarkeit. Bei pandas-Import der CSV-Dateien `keep_default_na=False` verwenden, damit die Modellbezeichnung `null` nicht als fehlender Wert interpretiert wird.

## Prüfung des historischen festen Excel-Tarifs

Lokale Prüfung: alle 1.300 historischen TEST-Profile wurden unabhängig aus den Tariffaktoren nachgerechnet. Die exportierte Arbeitsmappe wurde mit einer separaten Formel-Engine für 25 zufällig ausgewählte TEST-Profile und acht Grenzprofile ausgewertet (maximale relative Abweichung $`3{,}6\cdot10^{-15}`$). Ungültige Kategorie mit Wildcard und Exposure $`e=0`$ wurden abgewiesen. Microsoft Excel selbst wurde nicht interaktiv getestet.

## Reproduktion des festen Referenzstands

`archive/fixed/` enthält die aggregierten Ergebnisse des festen Tarifs für $`n=6500`$ und Seed 123 (Modellstand da6973a). Die CSV- und JSON-Werte wurden lokal durch eine separate Neuschätzung mit originalem statsmodels 0.14.6 reproduziert; der bereits geprüfte aktuelle Excel-Rechner wurde unverändert übernommen und seine Faktoren sowie Koeffizienten mit dem Fit verglichen. Der neue Lauf erzeugt zusätzlich die SVG-Lift-Grafik und die Oracle-Profiltabelle. Die Regressionstests vergleichen numerische Werte und Arbeitsmappeninhalte, nicht die XLSX-Zeitstempel. Der historische Snapshot in `archive/legacy/` bleibt für die Integritätsprüfung unverändert; sein Excel-Rechner enthält die bereits dokumentierten Einschränkungen.

## Provenienz der Instabilitätsstudie

Die ergänzende Auswertung vom 30.11.2026 zum Modellstand da6973a stützt sich auf die bereitgestellten Dateien `mc_selection_6500.csv`, `mc_selection_25000.csv` und `selection_fold_stability.csv`. Die Verfahrensfits wurden für diese ergänzende Auswertung nicht erneut ausgeführt. Die Zahlen wurden aus den gelieferten Ergebnissen gepaart nachgerechnet; der feste Tarif stimmt mit den ursprünglichen RMSE-Werten bis $`3\cdot10^{-16}`$ absolut überein. Die Prüfung verwendet Teilmengen der Bestätigungs-Seeds (erste 150 bzw. 40), keine zusätzliche unabhängige Bestätigung der festen Spezifikation.

## Qualitätssicherung des ausgewählten Tarifs (vor Einführung des neuen Layouts)

Der Python-Export vergleicht bei jedem Lauf die Faktorprognosen mit den Matrix-GLM-Prognosen auf sämtlichen TRAIN/TEST-Policen (relative und absolute Toleranz $`10^{-10}`$). Der neue Excel-Rechner nutzt ganzzahliges Alter, BM, Dichte und Exposure sowie zusätzliche gewählte Kategorien. Separate Faktoren je Komponente, Eingabeguards, sichtbare BM-Kappung und allgemeiner Kalibrierungsfaktor $`c`$. Die Alters-Lookup-Tabelle ist nach unteren Altersgrenzen aufsteigend sortiert. Der Excel-Rechner für Seed 123 wurde lokal mit einer unabhängigen Formel-Engine für 33 Profile einschließlich der Übergänge 25/26 und 30/31 nachgerechnet; maximale relative Abweichung $`2{,}8\cdot10^{-15}`$, acht ungültige Eingabekombinationen wurden abgewiesen. Kein interaktiver Microsoft-Excel-Test. Nominale Wald-Intervalle werden separat als CSV exportiert; Dichtekoeffizienten beziehen sich dort auf eine Einheit $`\log(d/100)`$ (Dichte $`d`$), im Tarif auf Verdopplung.

Historischer Prüfstand: sieben Referenzartefakte stimmten bytegenau mit den lokal erzeugten Dateien überein; 14 fokussierte Tests in einer rekonstruierten Umgebung mit statsmodels 0.14.6. Die Regressionstests vergleichen CSV/JSON numerisch, SVG byteweise sowie Excel-Formeln und Werte ohne XLSX-Zeitstempel. Das aktuelle Auswahlverfahren ist unabhängig von den Fits der historischen Vergleichsmodelle ausführbar.

Der historische Excel-Snapshot bleibt zur Integritätsprüfung unverändert; die Anwendungshinweise stehen im README.

## Technische Korrekturen

Poisson-Separation: Seien $`X_+`$ und $`X_0`$ die Teilmatrizen der Designmatrix für Policen mit positiver bzw. verschwindender Schadenanzahl. Bei vollem Designrang kann eine Richtung $`d`$ mit $`X_+d=0`$, $`X_0d\leq0`$ und mindestens einer strikten Ungleichung den Log-Likelihood-Wert entlang eines Strahls monoton verbessern. Nach homogener Normierung auf $`\mathbf{1}^{\top}X_0d=-1`$ wird die Existenz einer solchen Richtung als lineares Machbarkeitsproblem geprüft. Bei vollem Rang des Designs der positiven Counts ist keine solche Richtung möglich. Ein gefundener Strahl oder ein nicht eindeutig gelöster LP-Status führt zu einem expliziten Fehler statt eines scheinbar konvergierten Tarifs. Dies ist ein numerisches Verfahren, keine Garantie gegen alle schlecht konditionierten Fits.

Für die synthetische Domäne gelten ganzzahliges Alter 18–79, BM 50–160, Dichte 5–9999, Exposure $`0<e_i\leq1`$. Im Preprocessing fehlende TRAIN-Altersgruppen werden nicht mehr durch die Referenzgruppe ersetzt. Der aktuelle Python-Prädiktor prüft die Domäne und die Übereinstimmung von Alter und Altersband; der allgemeine Fallback für seltene andere Kategorien bleibt bestehen. Die Prämienkomponenten teilen sich in aktuellem Tarif, neuen und bisherigen Studien eine zentrale Rechenfunktion. Legacy-Formel und Abhängigkeit des aktuellen Fit-Exports von tariff_table bleiben vorerst erhalten. Die historischen Dateien werden nicht verändert.

## Weitere Prüfungen

Die ergänzenden Zahlen zur Großschadenallokation, zur Abweichung des festen Referenzbestands, zum erwarteten Exzess nach Alter und zum A/E unter der wahren Mittelwertfunktion sind Ergebnisse ergänzender Auswertungen. Sie sind als berichtete Ergebnisse einzuordnen; eine externe Validierung liegt nicht vor. Die Verweise aus README und Methodik führen hierher.

Eine ergänzende technische und statistische Auswertung vom 30.11.2026 zum Modellstand `17c56c7` berichtet die Reproduktion der 50 Replikationen der Altersstudie und der 900 Replikationen der Bestätigungsstudie. Dies ist keine externe Validierung. Die ursprünglichen numerischen Ergebnisse und historischen Tarife bleiben unverändert.

Der Release-Check prüft erlaubte Pfade, Metadaten und erreichbare Git-Historie unter Linux bei Pull Requests und manueller Ausführung. Er ersetzt keine manuelle Prüfung von Datenrechten, Metadaten und fachlicher Dokumentation.

## Ergänzende Kennzahlen der Bestätigungsstudie

Die 14 ursprünglichen SHA-256-Werte wurden erneut gegen das archivierte Studienmaterial geprüft. Die ergänzenden Kennzahlen im Studienarchiv beruhen auf diesen 900 unveränderten Replikationen. Die neuen Tabellen werden von `src.study_summary` erzeugt und zusätzlich durch `src.confirmation` exportiert; die bisherigen sechs Ausgabearten und ihre historischen Hashes werden nicht ersetzt.

## Ursprüngliche Durchführung der Altersstudie

Die lokal ausgeführte Studie nutzt statsmodels 0.14.6. Sie wurde mit identischen Generator-, Lade- und ursprünglichen Preprocessing-Dateien und einem lokal rekonstruierten GLM-Fitter gerechnet; keine vollständige lokale Repository-Integration. Die strengere Domänenprüfung wurde danach mit gezielt getesteten Funktionen ergänzt.

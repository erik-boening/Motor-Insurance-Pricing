# Kfz-Haftpflicht: Versicherungsmathematik und Pricing

Eine Fallstudie zur Schätzung des jährlichen Schadenbedarfs in der Kfz-Haftpflichtversicherung auf Basis ausschließlich synthetischer Daten.

## Auf einen Blick

- **Fragestellung:** Wie lassen sich Schadenhäufigkeit und Schadenhöhe zu einem risikogerechten Schadenbedarf verbinden?
- **Methodik:** Poisson- und Gamma-GLMs, Kreuzvalidierung und separater Großschadenzuschlag.
- **Ergebnis:** In 30 simulierten Beständen mit je 6.500 Policen sinkt der mediane relative RMSE des Schadenbedarfs bei gleicher Auswahlregel von 17,37 % auf 9,90 %, wenn die Kandidatenmenge eine generatorkonsistente Altersgrenze enthält; das gewählte Modell benötigt sechs Parameter (historischer Volltarif: 18,66 % bei 31 Parametern).
- **Anwendung:** [Interaktiver Excel-Tarifrechner](tariff/SYNTHETIC_calculator.xlsx) mit sichtbarem Rechenweg.

Die erweiterte Kandidatenmenge wurde in Kenntnis des Generators entworfen; der Vergleich isoliert daher nicht den Effekt der Kreuzvalidierung und ist keine externe Validierung. Gegenüber dem historischen Volltarif ändert sich zusätzlich die Großschadenallokation.

## Tarifrechner

**[Excel-Tarifrechner herunterladen](tariff/SYNTHETIC_calculator.xlsx)**

Der Rechner zeigt, wie sich Fahreralter, Bonus-Malus, Bevölkerungsdichte und Versicherungsdauer auf den erwarteten Schadenaufwand auswirken. Er berechnet einen modellierten Schadenbedarf, keinen Marktpreis. Die blau hinterlegten Eingaben sind veränderbar. Zehn Beispielprofile, zwei Alterskurven und ein sichtbarer Rechenweg machen die Berechnung nachvollziehbar.

![Excel-Tarifrechner mit Beispielprofil](tariff/SYNTHETIC_calculator_preview.png)

Beispiel: Für einen 35-jährigen Fahrer mit Bonus-Malus 100, einer Dichte von 5.000 Einwohnern/km² und einem vollen Versicherungsjahr ergibt sich ein geschätzter Schadenbedarf von 855,59 EUR. Im Simulationsmodell beträgt der tatsächliche Erwartungswert 815,61 EUR.

[Tariffaktoren](tariff/SYNTHETIC_tariff.csv) · [Koeffizienten](tariff/SYNTHETIC_coefficients.csv) · [Kennzahlen](tariff/SYNTHETIC_metrics.json) · [Vergleich mit der Modellwahrheit (Dichte 100, Randbereich)](tariff/SYNTHETIC_oracle_profiles.csv)

## Statistisches Modell

Die Schadenhäufigkeit wird mit einer Poisson-Regression und die gekappte Schadenhöhe mit einer gewichteten Gamma-Regression geschätzt. Die Versicherungsdauer geht als Offset in das Frequenzmodell ein. Seltene Großschäden werden getrennt berücksichtigt.

Der jährliche Schadenbedarf für ein Risikoprofil $`x`$ ist

$$
\widehat P(x)=\widehat\lambda(x)\,[c\widehat\mu_u(x)+\widehat m_u].
$$

Dabei ist $`\widehat\lambda`$ die erwartete jährliche Schadenanzahl, $`\widehat\mu_u`$ die erwartete gekappte Einzelschadenhöhe, $`c`$ der Kalibrierungsfaktor und $`\widehat m_u`$ der mittlere Exzess je Schaden. Bei Versicherungsdauer $`e`$ beträgt der erwartete Schadenaufwand $`e\widehat P(x)`$.

Die Modellauswahl erfolgt ausschließlich auf Trainingsdaten mittels Kreuzvalidierung und einer Regel, die kleinere Modelle bevorzugt. Für den Beispielbestand werden sechs GLM-Parameter statt ursprünglich 31 benötigt.

![Schadenbedarf nach Fahreralter: Schätzung und Modellwahrheit](docs/figures/02_schadenbedarf.svg)

Die getrennt geschätzten Altersgrenzen führen zu einer zusätzlichen Stufe bei Alter 30/31, die im Generator nicht vorkommt. Bei BM 100 und Dichte 5.000 überschätzt der Tarif den Schadenbedarf für Alter 26–30 um rund 23 % (1.003,32 statt 815,61 EUR). [Schadenhäufigkeit nach Alter](docs/figures/01_schadenhaeufigkeit.svg) · [Frequenz-Lift auf dem Testbestand](tariff/SYNTHETIC_lift.svg).

## Ergebnisse und Grenzen

50 zusätzliche simulierte Bestände erlauben den Vergleich von fünf Verfahren mit der bekannten Mittelwertfunktion. Die Abbildung zeigt je Verfahren separat den Median der Parameterzahl und des exposuregewichteten relativen RMSE des Schadenbedarfs.

![Modellkomplexität und relativer Schätzfehler](docs/figures/03_modellkomplexitaet.svg)

Die entscheidende Verbesserung in dieser Studie ist die Erweiterung des Kandidatensatzes: Bei gleicher 1-SE-Regel und gleicher Großschadenallokation sinkt der mediane relative RMSE von 17,37 % auf 9,90 % (6.500 Policen). Die 1-SE-Regel allein verbessert den Fehler hier nicht. Ihre isolierte Wirkung mit erweitertem Kandidatensatz wurde nicht untersucht. Die Schadenhöhenauswahl variiert zwischen den Beständen; die Grenze 30 wurde bei 6.500 Policen nur zweimal in 30 Läufen gewählt. Die Studie mit 900 Replikationen betrifft frühere feste Spezifikationen, nicht den aktuellen Tarif. [Vollständige Studienergebnisse](docs/METHODIK.md#studie-zur-altersstruktur).

Großschäden machen die Beurteilung des Tarifs schwierig: Zwei außergewöhnlich hohe Schäden dominieren den aus 776 TRAIN-Schäden geschätzten mittleren Exzess von 626,41 EUR je Schaden. Im TEST liegt kein Schaden oberhalb der Kappungsgrenze; die geschätzte Mittelwertfunktion überschätzt die Modellwahrheit dort im exposuregewichteten Mittel der relativen Abweichungen um 8,93 %. Der Großschadenexzess trägt zu diesem Fehler bei. Das Verhältnis von beobachtetem zu geschätztem Schadenaufwand (A/E) beträgt dort 0,7565; selbst mit dem wahren Erwartungswert des Generators als Prognose liegt es nur bei rund 0,832 (ergänzende Nachrechnung, siehe [Reproduktion](docs/TECHNISCHER_ANHANG.md#weitere-prüfungen)). Das ist kein hinreichender Grund, den Tarif pauschal zu senken. Der Beispielbestand wurde während der Entwicklung mehrfach untersucht.

Die Bonus-Malus-Kappung bei 150 wurde aus der früheren Modellspezifikation für die Vergleichbarkeit übernommen; im Generator besteht keine solche Kappung. Bei BM 160 unterschätzt sie isoliert den Frequenzfaktor um 3,34 %. Die Referenzdichte 100 liegt am Rand der simulierten Verteilung. Ein realer Tarif müsste unter anderem auf plausible, geglättete Altersverläufe, Marktverträglichkeit, Abwicklung und Inflation geprüft werden. Kosten, Steuern und Gewinnzuschläge sind nicht enthalten.

## Methodik und Reproduktion

[Methodik](docs/METHODIK.md) · [Reproduktion](docs/REPRODUKTION.md) · [Studienarchiv](docs/STUDIENARCHIV.md) · [Technischer Anhang](docs/TECHNISCHER_ANHANG.md) · [Grafiken](docs/figures/README.md)

Kernmodule: [Datenaufbereitung](src/prepare.py), [Modellauswahl](src/age_selection.py) und [Tarifberechnung](src/selected_tariff.py).

Python 3.13; keine externen Daten nötig. Zielordner muss leer sein.

~~~bash
python -m pip install -r requirements.txt
python -m pytest -q
python -m src.demo --output results/selected
~~~

Der Export aktualisiert die Excel-Vorlage mit den geschätzten Modellwerten. Excel berechnet die Formeln beim Öffnen neu. Die Vorschau zeigt den veröffentlichten Beispielbestand. Details zum Export stehen unter [Reproduktion](docs/REPRODUKTION.md#prüfung-des-aktuellen-excel-layouts).

### Verzeichnisübersicht

| Ordner | Inhalt |
|---|---|
| [tariff/](tariff/) | Aktueller Tarif, Excel-Rechner und Kennzahlen |
| [docs/](docs/) | Methodik, Grafiken und Reproduktionsnachweise |
| [src/](src/) und [tests/](tests/) | Modellierung, Export und automatisierte Prüfungen |
| [archive/fixed/](archive/fixed/) und [archive/legacy/](archive/legacy/) | Historische Referenzstände, ausschließlich zur Reproduktion |

Der aktuelle Rechner liegt ausschließlich in `tariff/`. Die historischen Rechner dienen nur der Reproduktion; insbesondere der Rechner in `archive/legacy/` hat bekannte Eingabebeschränkungen.

**Literatur:** Klugman, S. A., Panjer, H. H. und Willmot, G. E. (2019): [Loss Models: From Data to Decisions](https://www.wiley.com/en-us/loss-models-from-data-to-decisions-5th-edition-p-9781119523789), 5. Auflage, Wiley. Goldburd et al., [Generalized Linear Models for Insurance Rating](https://www.casact.org/monograph/cas-monograph-no-5); Noll, Salzmann, Wüthrich, [Case Study: French Motor Third-Party Liability Claims](https://doi.org/10.2139/ssrn.3164764).

**Lizenz:** [MIT](LICENSE).

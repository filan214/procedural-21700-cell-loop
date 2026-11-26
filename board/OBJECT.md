# 21700 • object study

An unmarked 21 × 70 mm energy cell with a wound NMC positive electrode, graphite-rich negative electrode, a hollow mandrel bore and a resettable cap PTC. Each ID denotes a tracked component or a group of turns. Six telescoping bands reveal one continuous wound laminate. The split, the motion of the welds and the sliding crimp are exploded-view conventions.

## Evidence and model choices

| Quantity | Value used in the picture | Basis |
|---|---|---|
| Ambient and charge interval | 25 °C ambient, 0–45 °C rated charging | The M50A energy-cell sheet gives 0–45 °C for charge and −30–60 °C for discharge. The warm scan from 25 to 45 occupies part of that charge range. [Manufacturer sheet](https://www.molicel.com/wp-content/uploads/INR21700M50A_1.4_Product-Data-Sheet-of-INR-21700-M50A-80097.pdf) |
| Alarm at 60 °C | A diagnostic alarm at the upper discharge rating | The charge-temperature violation begins at 45 °C. The earlier charge warning and the later over-limit plate have distinct meanings. |
| Abusive charge | A nominal 3C scenario, hidden from the HUD | The reference 5 Ah cell has a 0.5C standard charge. A separate high-energy 21700 study reports 0.3C standard and 0.7C rapid for its M50T. A 3C fault is six times the first reference's standard charge and about 4.3 times the second reference's rapid charge. The temperature history is prescribed. The sources give no validated 3C thermal trajectory for this composite cell. [Comparative charge study, table 4](https://www.mdpi.com/2313-0105/9/2/83) |
| PTC switch | 90 °C at the ring at frame 234 | A cylindrical closure patent specifies a polymer PTC transition between 80 and 100 °C. The film chooses a point within this design range. PTC resistance rises steeply, limiting current. The simulated charger then latches off, providing the zero-current cooling interval. [Cap assembly](https://patents.google.com/patent/CN102694135A/en) |
| CID and vent | Intact throughout | The tab attaches to the current-collector plate below the diaphragm. A spot weld joins the contact to the movable diaphragm. Pressure can break this link before a higher-pressure vent opens. The metal pair forms a single interrupt assembly. The scenario assumes pressure below activation. [Experimental protection study](https://www.mdpi.com/1996-1073/17/19/4785) |
| Hot spot | Core probe peaks at 95 °C, frame 240 | An illustrative post-cut probe lag includes residual heat from ongoing local reactions or redistribution from hotter unresolved material. A passive body cannot increase its global maximum through conduction alone. The peak is the highest displayed probe reading. Cooling establishes thermal recovery only. |
| Thermal runaway reference | 132 °C, labelled as an ARC study reference | Shelke et al. predicted onset between 131 and 132 °C for their 21700 using a model validated against thermal-abuse experiments. Chemistry, state of charge, heating protocol and onset definition affect this reference. [Warwick study](https://wrap.warwick.ac.uk/id/eprint/166297/) |
| Geometry | Generic 21.00 mm × 70.00 mm envelope | Chen et al. measured this envelope for an energy cell. The M50A sheet gives maximum dimensions of 21.7 mm and 70.2 mm. Internal construction here combines measured laminate dimensions with explicitly assumed closure dimensions. [Teardown](https://doi.org/10.1149/1945-7111/ab9050) |

### Scale and time

`T(v) = 25 + 70 v^1.6` °C. The inverse gives 0.64841978 at 60 °C. The extra brown stop there holds the cold side of the boundary. Temperatures describe local probes on parts. A field pass can show colder regions of the same part. Iridescent highlights and copper are graded below the pre-alarm red test.

| Frames | Beat | Simulated time |
|---|---|---|
| 0–167 | Ambient survey, separation, core acquisition and reverse seating | Thermal clock held at 00:00 |
| 168–215 | Simulated charging, positive tab and core lead | 240×, from 00:00 to 06:16 |
| 216–245 | Warning, 60 °C crossed at 222, PTC at 234, core peak at 240 | 240×, crossing at 07:12, trip at 08:48, peak at 09:36 |
| 246–287 | Heat leaves the surface and negative end first. Charger stays latched off. The final portrait closes the optical loop. | At 246 the clock reads 10:24. Cooling is compressed 1800× through 270, reaching 34:24. The clean portrait hides the clock. |

The recovery period includes heat loss to ambient. The PTC returns to its low-resistance state in the simulated tail, with charger power still off. The clock and stylized field describe a scenario, separate from the experimentally sourced component ratings.

### Dimensions

The Python dictionary `D` is the authoritative drawing table. Local axes use millimetres with positive z toward the button and z = 0 at mid-height. Fine geometry can be enlarged for visibility.

| Drawing constant | Value | Basis |
|---|---:|---|
| outer_d | 21.0 mm | Chen et al., measured layer or envelope |
| height | 70.0 mm | Chen et al., measured layer or envelope |
| can_d | 20.84 mm | Illustrator's closure or winding dimension |
| wall | 0.2 mm | Illustrator's closure or winding dimension |
| bottom | 0.3 mm | Illustrator's closure or winding dimension |
| sleeve | 0.08 mm | Illustrator's closure or winding dimension |
| bead_depth | 0.54 mm | Illustrator's closure or winding dimension |
| bead_below_top | 3.6 mm | Illustrator's closure or winding dimension |
| button_d | 9.0 mm | Illustrator's closure or winding dimension |
| button_rise | 0.8 mm | Illustrator's closure or winding dimension |
| roll_d | 20.12 mm | Illustrator's closure or winding dimension |
| bore_d | 2.4 mm | Illustrator's closure or winding dimension |
| roll_height | 61.8 mm | Illustrator's closure or winding dimension |
| roll_z | -2.5 mm | Illustrator's closure or winding dimension |
| al_um | 16 µm | Chen et al., measured layer or envelope |
| cu_um | 12 µm | Chen et al., measured layer or envelope |
| positive_um | 75.6 µm | Chen et al., measured layer or envelope |
| negative_um | 85.2 µm | Chen et al., measured layer or envelope |
| separator_um | 12 µm | Chen et al., measured layer or envelope |
| display_pitch | 0.74 mm | Illustrator's closure or winding dimension |
| cap_z | 34.2 mm | Illustrator's closure or winding dimension |

### Tracked component schedule

The winding pitch is exaggerated to reveal the bare collector margin, granular coating and separator edge. The actual double-sided stack repeats at roughly 0.374 mm per turn. The six bands share one spiral phase. The SEI and absorbed electrolyte remain within the anode and porous laminate. Each weld ID represents a tracked weld region.

| ID | Component | Group | Primary material | Centre z, mm | Explode Δx / Δy / Δz, mm | Heat weight |
|---|---|---|---|---:|---|---:|
| P01 | Sleeve | shell | PET | -0.25 | 0 / 0 / 94 | 0.31 |
| P02 | Crown washer | shell | Fibre | 33.95 | 0 / 0 / 55 | 0.47 |
| P03 | Drawn can | shell | Steel | -0.4 | 0 / 0 / -91 | 0.42 |
| P04 | Positive cap | shell | Steel | 34.2 | 0 / 0 / 49 | 0.64 |
| P05 | Winding 01 | core | Laminate | -2.5 | 0 / 0 / 26 | 1.00 |
| P06 | Winding 02 | core | Laminate | -2.5 | 0 / 0 / -23 | 0.94 |
| P07 | Winding 03 | core | Laminate | -2.5 | 0 / 0 / 20 | 0.87 |
| P08 | Winding 04 | core | Laminate | -2.5 | 0 / 0 / -17 | 0.81 |
| P09 | Winding 05 | core | Laminate | -2.5 | 0 / 0 / 14 | 0.74 |
| P10 | Winding 06 | core | Laminate | -2.5 | 0 / 0 / -11 | 0.68 |
| P11 | Separator wrap | core | Separator | -2.5 | 0 / 0 / -31 | 0.57 |
| P12 | Wrap tape | core | Polyimide | -2.5 | 0 / 0 / -34 | 0.54 |
| P13 | Positive tab | core | Aluminium | 28.75 | 11 / 0 / 22 | 0.99 |
| P14 | Negative tab | core | Nickel | -33.65 | -10 / 0 / -25 | 0.58 |
| P15 | PTC ring | small | PTC | 33.8 | 0 / 0 / 41 | 0.96 |
| P16 | CID contact plate | small | Aluminium | 31.92 | 0 / 0 / 29 | 0.74 |
| P17 | Scored diaphragm | small | Aluminium | 33.02 | 0 / 0 / 35 | 0.81 |
| P18 | CID spot weld | small | Aluminium | 32.4 | 0 / 0 / 32 | 0.77 |
| P19 | CID spacer | small | PP | 32.02 | 0 / 0 / 26 | 0.66 |
| P20 | Crimp gasket | small | PP | 32.84 | 0 / 0 / 21 | 0.56 |
| P21 | Upper insulator | small | Fibre | 29.66 | 0 / 0 / 16 | 0.68 |
| P22 | Lower insulator | small | Fibre | -33.74 | 0 / 0 / -19 | 0.39 |
| P23 | Positive tab tape | small | Polyimide | 27.67 | 10 / 0 / 17 | 0.85 |
| P24 | Negative tab tape | small | Polyimide | -32.94 | -9 / 0 / -20 | 0.46 |
| P25 | Positive tab weld | small | Aluminium | 31.66 | 7 / 0 / 24 | 0.94 |
| P26 | Negative tab weld | small | Nickel | -34.62 | -7 / 0 / -29 | 0.52 |

# Zolyx Poke

Et lille retrospil i Python. Fyld mindst 75 % af banen, før dine tre liv er brugt.

## Start spillet

Kør fra projektmappen med Python 3.10 eller nyere og Tkinter. En almindelig Python-installation til Windows inkluderer Tkinter.

```powershell
python Main/zolyx_poke.py
```

## Styring

- **Piletaster** flytter spilleren og tegner en streg gennem det åbne felt.
- **P** sætter spillet på pause og fortsætter det igen.
- **R** starter et nyt spil. **Esc** lukker vinduet.

Før stregen tilbage til kanten eller et udfyldt felt. Stregen bliver permanent, og afsnørede områder uden spøgelser bliver fyldt. Hvis et spøgelse rammer dig eller den åbne streg, mister du et liv og ryger tilbage til det sted, hvor du begyndte at tegne. Kanten tæller ikke med i procenten.

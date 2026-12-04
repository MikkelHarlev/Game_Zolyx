# Zolyx Poke

Et lille retrospil i Python. Du starter med tre liv. Fyld mindst 75 % for at klare en bane og få et ekstra liv.

## Start spillet

Kør fra projektmappen med Python 3.10 eller nyere, Tkinter og Pillow. En almindelig Python-installation til Windows inkluderer Tkinter.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe Main/zolyx_poke.py
```

Spøgelserne svæver og kigger i bevægelsesretningen. Små lysprikker følger fyldebølgen, og sejrsfyldningen får ekstra gyldne gnister. På Windows 10 og nyere får den almindelige fyldning et dybere sug, og ved sejr bygger klokketoner op til et basslag og en akkord.

Når du starter et nyt spil, kan du skrive et banenummer og trykke **Enter**. Tryk **Enter** uden at skrive et nummer for at vælge bane 1. Du starter med tre liv og nul point på den valgte bane.

## Styring

- **Piletaster** flytter spilleren og tegner en streg gennem det åbne felt.
- **P** sætter spillet på pause og fortsætter det igen.
- **Enter** bekræfter banevalget, går videre efter en klaret bane eller åbner banevalget efter spillets afslutning.
- **H** viser og lukker highscorelisten.
- **Lydknappen** eller **M** slår baggrundsmusik og almindelige lyde til og fra. Sejrsfyldningen har altid lyd.
- **R** starter et nyt spil. **Esc** lukker vinduet.

Før stregen tilbage til kanten eller et udfyldt felt. Stregen bliver permanent, og afsnørede områder uden spøgelser bliver fyldt. Hvis et spøgelse rammer dig eller den åbne streg, mister du et liv og ryger tilbage til det sted, hvor du begyndte at tegne. Kanten tæller ikke med i procenten.

## Point

En klaret bane giver 1.000 point. Bonussen er 10 gange kvadratet på antallet af hele procentpoint over 75 %. Ved 80 % giver banen 1.250 point, og ved 90 % giver den 3.250 point. Point og liv følger med til næste bane, og du kan samle mere end tre liv.

De ti bedste spilforløb gemmes lokalt i `~/.zolyx-poke/highscores.sqlite3`. Når din score kommer på listen, skriver du tre initialer og trykker **Enter**. Initialerne følger med, hvis du forbedrer scoren på de næste baner.

## Baner

Du starter med tre spøgelser. På bane 2 kommer der ét mere, og på bane 3 stiger farten. Derefter skifter banerne mellem flere og hurtigere spøgelser, indtil der er otte på bane 10.

Bane 10 introducerer fire forhindringer. Der kommer to mere pr. bane, så længe der er plads til at sprede dem ud. Fra bane 13 er der mindst ti forhindringer, og spøgelserne bliver igen lidt hurtigere for hver bane. Spøgelserne skifter retning, når de rammer en forhindring. Spilleren mister et liv ved berøring, også efter at området omkring forhindringen er fyldt. Forhindringer tæller ikke med i banens fyldbare areal.

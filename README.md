# Decibella

Decibella is a local-first VS Code extension for everyday hearing-protection planning. It turns planned noisy activities—concerts, commutes, gym classes, headphones, tools, sports venues, workshops, and impulse-noise contexts—into a conservative daily noise-dose budget.

The TypeScript extension shell provides command-palette access and a local webview. The deterministic audiology model lives in `python/decibella/` to keep the domain logic in Python.

## Features

- Command: `Decibella: Open Noise-Dose Planner` (`decibella.openPlanner`)
- Command: `Decibella: Generate Sample JSON Report` (`decibella.generateSampleReport`)
- Local webview for entering activity, dBA/preset, duration, protection type, fit, worn fraction, impulse flag, and symptoms
- Python core using an 85 dBA / 8 hour anchor and conservative 3 dB exchange rate
- Conservative hearing-protection derating: attenuation depends on protector type, NRR if supplied, fit confidence, and worn fraction
- Symptom and impulse-noise boundaries that override numeric optimization
- Sample JSON fixture and CLI report generation

## Install / run locally

```bash
cd ~/builds/decibella
npm install
npm run compile
```

Open the folder in VS Code, press `F5` to launch an Extension Development Host, then run `Decibella: Open Noise-Dose Planner` from the command palette.

## Python CLI

```bash
cd ~/builds/decibella
python3 -m decibella.cli fixtures/sample-plan.json --pretty
```

If running directly from the repository without installing the package, use:

```bash
PYTHONPATH=python python3 -m decibella.cli fixtures/sample-plan.json --pretty
```

## Tests

```bash
cd ~/builds/decibella
npm run compile       # TypeScript extension shell compile check
python3 -m pytest     # Python audiology model tests
npm test              # both checks
```

## Model notes

- Anchor: 85 dBA for 480 minutes (8 hours)
- Exchange rate: every +3 dB halves recommended time / doubles dose
- Dose is additive across same-day events
- Protection is credited conservatively and only according to plausible fit and worn fraction
- Unknown levels should use broad presets rather than fake precision
- Fireworks, firearm/blast, siren, impact, and other impulse-noise contexts are routed to avoidance/professional guidance rather than “optimized” as ordinary dose

## Safety disclaimer

Decibella is planning guidance only. It is not a calibrated sound meter, medical device, diagnosis, audiogram, tinnitus or hearing-loss treatment, occupational/legal compliance calculator, or replacement for professional medical/audiology advice. Ear pain, sudden hearing change, vertigo, drainage, one-sided symptoms, blast exposure, or ringing/muffled hearing that persists should prompt professional guidance.

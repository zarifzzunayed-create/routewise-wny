# AdaptivePrep

An adaptive practice engine for AP Calculus AB, AP Physics 1, and AP Chemistry.
It builds a live knowledge profile per topic, respects a prerequisite graph
between topics, and selects each next question based on the student's
weakest unlocked skill and estimated mastery level.

## Running locally

```bash
npm install
npm run dev
```

Then open the local URL Vite prints (usually http://localhost:5173).

## Building for production

```bash
npm run build
npm run preview
```

## Project structure

```
adaptive-prep/
├── index.html
├── package.json
├── vite.config.js
└── src/
    ├── main.jsx      # React entry point
    ├── index.css     # base styles
    └── App.jsx       # the whole app: topics, question banks, adaptive engine, UI
```

## Extending it

- Add a new subject by adding a `TOPICS` array and `QUESTIONS` array in
  `App.jsx`, then registering it in the `SUBJECTS` object.
- Add more questions to an existing subject by appending to its `QUESTIONS`
  array — each needs a `topic`, `difficulty` (1–3), `prompt`, `options`,
  `correct` index, and `explanation`.
- The adaptive engine (mastery update rule, topic selection, question
  selection) lives in the functions above the `AdaptivePrep` component and
  is subject-agnostic, so it doesn't need to change when you add content.

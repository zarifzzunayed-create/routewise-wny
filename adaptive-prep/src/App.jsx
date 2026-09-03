import { useState } from "react";
import { Lock, CheckCircle2, XCircle, RotateCcw, PenLine, Sigma, Atom, FlaskConical } from "lucide-react";

const UNLOCK_THRESHOLD = 60;
const MASTERED_THRESHOLD = 85;
const clamp = (n, lo, hi) => Math.min(hi, Math.max(lo, n));

// ---------------------------------------------------------------------------
// SUBJECT: AP Calculus AB
// ---------------------------------------------------------------------------
const CALC_TOPICS = [
  { id: "limits", name: "Limits", prereqs: [] },
  { id: "deriv-basics", name: "Derivatives Basics", prereqs: ["limits"] },
  { id: "prod-quot", name: "Product & Quotient Rule", prereqs: ["deriv-basics"] },
  { id: "chain", name: "Chain Rule", prereqs: ["deriv-basics"] },
  { id: "implicit", name: "Implicit Differentiation", prereqs: ["chain"] },
  { id: "applications", name: "Applications of Derivatives", prereqs: ["chain", "prod-quot"] },
];
const CALC_QUESTIONS = [
  { id: "l1", topic: "limits", difficulty: 1, prompt: "lim(x→2) (3x + 1) = ?", options: ["5", "6", "7", "9"], correct: 2, explanation: "Direct substitution: 3(2) + 1 = 7." },
  { id: "l2", topic: "limits", difficulty: 1, prompt: "lim(x→0) sin(x)/x = ?", options: ["0", "1", "undefined", "∞"], correct: 1, explanation: "This is the classic special limit — it equals 1." },
  { id: "l3", topic: "limits", difficulty: 2, prompt: "lim(x→3) (x² − 9)/(x − 3) = ?", options: ["0", "3", "6", "9"], correct: 2, explanation: "Factor: (x−3)(x+3)/(x−3) = x+3 → 3+3 = 6." },
  { id: "l4", topic: "limits", difficulty: 2, prompt: "lim(x→∞) (2x² + 3)/(x² − 1) = ?", options: ["0", "1", "2", "∞"], correct: 2, explanation: "Same degree top and bottom → ratio of leading coefficients: 2/1 = 2." },
  { id: "l5", topic: "limits", difficulty: 3, prompt: "lim(x→0) (1 − cos x)/x² = ?", options: ["0", "1/2", "1", "∞"], correct: 1, explanation: "A standard result from the Taylor expansion of cos x — the limit is 1/2." },
  { id: "d1", topic: "deriv-basics", difficulty: 1, prompt: "d/dx [x³] = ?", options: ["x²", "3x²", "3x³", "x³/3"], correct: 1, explanation: "Power rule: bring down the exponent, subtract 1: 3x²." },
  { id: "d2", topic: "deriv-basics", difficulty: 1, prompt: "d/dx [5] = ?", options: ["0", "5", "1", "x"], correct: 0, explanation: "The derivative of any constant is 0." },
  { id: "d3", topic: "deriv-basics", difficulty: 2, prompt: "d/dx [4x³ − 2x + 7] = ?", options: ["12x² − 2", "12x² + 7", "4x² − 2", "12x³ − 2"], correct: 0, explanation: "Differentiate term by term: 12x² − 2 (the constant 7 drops out)." },
  { id: "d4", topic: "deriv-basics", difficulty: 2, prompt: "d/dx [√x] = ?", options: ["1/(2√x)", "√x/2", "2√x", "1/√x"], correct: 0, explanation: "√x = x^(1/2), so the derivative is (1/2)x^(−1/2) = 1/(2√x)." },
  { id: "d5", topic: "deriv-basics", difficulty: 3, prompt: "d/dx [1/x²] = ?", options: ["−2/x³", "2/x³", "−1/x³", "1/x²"], correct: 0, explanation: "1/x² = x⁻², so the derivative is −2x⁻³ = −2/x³." },
  { id: "p1", topic: "prod-quot", difficulty: 1, prompt: "Which rule finds d/dx[f(x)·g(x)]?", options: ["f'(x)g'(x)", "f'(x)g(x) + f(x)g'(x)", "f'(x)/g(x)", "f(x)g(x)"], correct: 1, explanation: "The product rule: derivative of the first times the second, plus the first times the derivative of the second." },
  { id: "p2", topic: "prod-quot", difficulty: 2, prompt: "d/dx [x² sin x] = ?", options: ["2x sin x + x² cos x", "2x cos x", "x² cos x", "2x sin x − x² cos x"], correct: 0, explanation: "Product rule: (2x)(sin x) + (x²)(cos x)." },
  { id: "p3", topic: "prod-quot", difficulty: 2, prompt: "d/dx [x/(x+1)] = ?", options: ["1/(x+1)²", "x/(x+1)²", "−1/(x+1)²", "1/(x+1)"], correct: 0, explanation: "Quotient rule: [(1)(x+1) − x(1)] / (x+1)² = 1/(x+1)²." },
  { id: "p4", topic: "prod-quot", difficulty: 2, prompt: "d/dx [x³eˣ] = ?", options: ["3x²eˣ + x³eˣ", "3x²eˣ", "x³eˣ", "3x²eˣ − x³eˣ"], correct: 0, explanation: "Product rule: (3x²)(eˣ) + (x³)(eˣ), which factors to x²eˣ(3+x)." },
  { id: "p5", topic: "prod-quot", difficulty: 3, prompt: "d/dx [sin(x)/x²] = ?", options: ["(x cos x − 2 sin x)/x³", "(x cos x + 2 sin x)/x³", "cos x / 2x", "(cos x − sin x)/x³"], correct: 0, explanation: "Quotient rule: [cos(x)·x² − sin(x)·2x] / x⁴ simplifies to (x cos x − 2 sin x)/x³." },
  { id: "c1", topic: "chain", difficulty: 1, prompt: "d/dx [(3x + 1)⁴] = ?", options: ["12(3x+1)³", "4(3x+1)³", "3(3x+1)³", "4(3x+1)⁴"], correct: 0, explanation: "Chain rule: 4(3x+1)³ times the inner derivative (3) = 12(3x+1)³." },
  { id: "c2", topic: "chain", difficulty: 1, prompt: "d/dx [sin(2x)] = ?", options: ["cos(2x)", "2cos(2x)", "−2cos(2x)", "2sin(2x)"], correct: 1, explanation: "Chain rule: cos(2x) times the inner derivative (2) = 2cos(2x)." },
  { id: "c3", topic: "chain", difficulty: 2, prompt: "d/dx [e^(x²)] = ?", options: ["e^(x²)", "2x·e^(x²)", "x²e^(x²)", "2e^(x²)"], correct: 1, explanation: "Chain rule: e^(x²) times the inner derivative (2x) = 2x·e^(x²)." },
  { id: "c4", topic: "chain", difficulty: 2, prompt: "d/dx [ln(5x)] = ?", options: ["1/x", "5/x", "1/(5x)", "5"], correct: 0, explanation: "Chain rule: (1/5x)·5 = 1/x — the 5's cancel." },
  { id: "c5", topic: "chain", difficulty: 3, prompt: "d/dx [√(x² + 1)] = ?", options: ["x/√(x²+1)", "1/√(x²+1)", "2x/√(x²+1)", "x/(x²+1)"], correct: 0, explanation: "Chain rule: (1/2)(x²+1)^(−1/2)·(2x) = x/√(x²+1)." },
  { id: "i1", topic: "implicit", difficulty: 1, prompt: "Implicit differentiation is needed when:", options: ["y is already isolated", "y can't easily be solved for in terms of x", "the function has no y term", "you're taking a second derivative"], correct: 1, explanation: "It lets you differentiate equations that mix x and y without solving for y first." },
  { id: "i2", topic: "implicit", difficulty: 2, prompt: "Given x² + y² = 25, dy/dx = ?", options: ["−x/y", "x/y", "−y/x", "y/x"], correct: 0, explanation: "Differentiate both sides: 2x + 2y y' = 0, so y' = −x/y." },
  { id: "i3", topic: "implicit", difficulty: 2, prompt: "Given xy = 6, dy/dx = ?", options: ["−y/x", "y/x", "−x/y", "x/y"], correct: 0, explanation: "Product rule on xy: y + x y' = 0, so y' = −y/x." },
  { id: "i4", topic: "implicit", difficulty: 3, prompt: "Given x²y + y³ = 5, dy/dx = ?", options: ["−2xy / (x² + 3y²)", "2xy / (x² + 3y²)", "−2xy / (x² − 3y²)", "−2x / 3y²"], correct: 0, explanation: "Differentiating: 2xy + x²y' + 3y²y' = 0 → y'(x² + 3y²) = −2xy → y' = −2xy/(x²+3y²)." },
  { id: "i5", topic: "implicit", difficulty: 3, prompt: "Given sin(y) = x, dy/dx = ?", options: ["1/cos(y)", "cos(y)", "−1/cos(y)", "sin(y)"], correct: 0, explanation: "Differentiate both sides: cos(y)·y' = 1, so y' = 1/cos(y)." },
  { id: "a1", topic: "applications", difficulty: 1, prompt: "The derivative of a function at a point represents:", options: ["the area under the curve", "the slope of the tangent line", "the y-intercept", "the average value"], correct: 1, explanation: "The derivative gives the instantaneous rate of change — the slope of the tangent line." },
  { id: "a2", topic: "applications", difficulty: 2, prompt: "Critical points of f(x) = x³ − 3x occur at:", options: ["x = −1, 1", "x = 0", "x = −3, 3", "x = 1"], correct: 0, explanation: "f'(x) = 3x² − 3 = 0 → x² = 1 → x = ±1." },
  { id: "a3", topic: "applications", difficulty: 2, prompt: "If position is s(t) = t³ − 6t² + 9t, the velocity function v(t) is:", options: ["3t² − 12t + 9", "t² − 6t + 9", "3t² − 6t", "3t² − 12t"], correct: 0, explanation: "Velocity is the derivative of position: v(t) = 3t² − 12t + 9." },
  { id: "a4", topic: "applications", difficulty: 3, prompt: "For f(x) = x³ − 3x, the second derivative test classifies x = −1 as:", options: ["a local maximum", "a local minimum", "an inflection point", "not a critical point"], correct: 0, explanation: "f''(x) = 6x, so f''(−1) = −6 < 0, meaning x = −1 is a local maximum." },
  { id: "a5", topic: "applications", difficulty: 3, prompt: "The maximum value of f(x) = −x² + 4x + 1 is:", options: ["5", "4", "1", "2"], correct: 0, explanation: "f'(x) = −2x + 4 = 0 → x = 2. f(2) = −4 + 8 + 1 = 5." },
];

// ---------------------------------------------------------------------------
// SUBJECT: AP Physics 1
// ---------------------------------------------------------------------------
const PHYS_TOPICS = [
  { id: "kinematics", name: "Kinematics", prereqs: [] },
  { id: "newton", name: "Newton's Laws", prereqs: ["kinematics"] },
  { id: "circular", name: "Circular Motion & Gravitation", prereqs: ["newton"] },
  { id: "work-energy", name: "Work, Energy & Power", prereqs: ["newton"] },
  { id: "momentum", name: "Momentum & Impulse", prereqs: ["newton"] },
  { id: "shm", name: "Simple Harmonic Motion", prereqs: ["work-energy", "circular"] },
];
const PHYS_QUESTIONS = [
  { id: "k1", topic: "kinematics", difficulty: 1, prompt: "A car accelerates from rest at 2 m/s² for 5 s. Its velocity is:", options: ["5 m/s", "10 m/s", "20 m/s", "2.5 m/s"], correct: 1, explanation: "v = at = 2 × 5 = 10 m/s." },
  { id: "k2", topic: "kinematics", difficulty: 1, prompt: "Displacement differs from distance because displacement:", options: ["is always larger", "includes direction", "is measured in different units", "can't be negative"], correct: 1, explanation: "Displacement is a vector — it has both magnitude and direction; distance is a scalar." },
  { id: "k3", topic: "kinematics", difficulty: 2, prompt: "An object is dropped from rest and falls for 3 s (g = 10 m/s²). Distance fallen:", options: ["30 m", "45 m", "60 m", "90 m"], correct: 1, explanation: "d = ½gt² = ½ × 10 × 9 = 45 m." },
  { id: "k4", topic: "kinematics", difficulty: 2, prompt: "A ball thrown straight up returns to its start after 4 s total flight (g = 10 m/s²). Its initial velocity was:", options: ["10 m/s", "20 m/s", "40 m/s", "5 m/s"], correct: 1, explanation: "Time up is 2 s, so v₀ = g·t_up = 10 × 2 = 20 m/s." },
  { id: "k5", topic: "kinematics", difficulty: 3, prompt: "Car A moves at a constant 20 m/s from a point. Car B starts from rest at the same point, accelerating at 4 m/s². When does B catch A?", options: ["5 s", "8 s", "10 s", "20 s"], correct: 2, explanation: "Set 20t = 2t² → t = 10 s (ignoring t = 0)." },
  { id: "n1", topic: "newton", difficulty: 1, prompt: "A net force of 10 N acts on a 2 kg object. Its acceleration is:", options: ["2 m/s²", "5 m/s²", "10 m/s²", "20 m/s²"], correct: 1, explanation: "Newton's second law: a = F/m = 10/2 = 5 m/s²." },
  { id: "n2", topic: "newton", difficulty: 1, prompt: "Newton's third law states that when object A exerts a force on object B:", options: ["B accelerates faster than A", "B exerts an equal and opposite force on A", "A's force is doubled", "no force acts on A"], correct: 1, explanation: "Forces come in equal and opposite action–reaction pairs." },
  { id: "n3", topic: "newton", difficulty: 2, prompt: "A 5 kg box is pushed with 20 N while friction opposes it with 5 N. Its acceleration is:", options: ["1 m/s²", "3 m/s²", "4 m/s²", "5 m/s²"], correct: 1, explanation: "Net force = 20 − 5 = 15 N; a = 15/5 = 3 m/s²." },
  { id: "n4", topic: "newton", difficulty: 2, prompt: "An object is in equilibrium (moving at constant velocity or at rest) when:", options: ["it has no mass", "the net force on it is zero", "it has no acceleration but nonzero net force", "gravity is absent"], correct: 1, explanation: "Equilibrium means the net force — and therefore acceleration — is zero." },
  { id: "n5", topic: "newton", difficulty: 3, prompt: "A 10 kg block sits on a frictionless 30° incline (g = 10 m/s²). Its acceleration along the incline is:", options: ["2.5 m/s²", "5 m/s²", "8.7 m/s²", "10 m/s²"], correct: 1, explanation: "a = g·sin(30°) = 10 × 0.5 = 5 m/s²." },
  { id: "cm1", topic: "circular", difficulty: 1, prompt: "Centripetal acceleration is given by:", options: ["a = v/r", "a = v²/r", "a = vr²", "a = v²r"], correct: 1, explanation: "The formula for centripetal acceleration is a = v²/r." },
  { id: "cm2", topic: "circular", difficulty: 1, prompt: "The centripetal force on an object moving in a circle points:", options: ["outward, away from the center", "toward the center", "tangent to the circle", "in the direction of motion"], correct: 1, explanation: "Centripetal force always points toward the center of the circular path." },
  { id: "cm3", topic: "circular", difficulty: 2, prompt: "A 2 kg object moves in a circle of radius 0.5 m at 4 m/s. The centripetal force is:", options: ["16 N", "32 N", "64 N", "8 N"], correct: 2, explanation: "F = mv²/r = 2 × 16 / 0.5 = 64 N." },
  { id: "cm4", topic: "circular", difficulty: 2, prompt: "Gravitational force follows F = Gm₁m₂/r². If r doubles, the force becomes:", options: ["half as strong", "twice as strong", "one-quarter as strong", "four times as strong"], correct: 2, explanation: "Force is inversely proportional to r², so doubling r reduces force to 1/4." },
  { id: "cm5", topic: "circular", difficulty: 3, prompt: "For a satellite whose orbit is held up entirely by gravity, orbital speed v equals:", options: ["√(GM/r)", "√(GM/r²)", "GM/r", "√(2GM/r)"], correct: 0, explanation: "Setting GMm/r² = mv²/r and solving for v gives v = √(GM/r)." },
  { id: "we1", topic: "work-energy", difficulty: 1, prompt: "If a force acts perpendicular to an object's displacement, the work it does is:", options: ["maximum", "zero", "negative", "equal to the force"], correct: 1, explanation: "W = Fd·cos(θ); at θ = 90°, cos(θ) = 0, so work is zero." },
  { id: "we2", topic: "work-energy", difficulty: 1, prompt: "Kinetic energy is given by:", options: ["KE = mv", "KE = ½mv²", "KE = mgh", "KE = Fd"], correct: 1, explanation: "Kinetic energy is one-half mass times velocity squared." },
  { id: "we3", topic: "work-energy", difficulty: 2, prompt: "A 4 kg object moves at 3 m/s. Its kinetic energy is:", options: ["6 J", "12 J", "18 J", "36 J"], correct: 2, explanation: "KE = ½(4)(3²) = ½ × 4 × 9 = 18 J." },
  { id: "we4", topic: "work-energy", difficulty: 2, prompt: "The work–energy theorem states that the net work done on an object equals:", options: ["its change in momentum", "its change in kinetic energy", "its final velocity", "the force applied to it"], correct: 1, explanation: "Net work equals the change in an object's kinetic energy." },
  { id: "we5", topic: "work-energy", difficulty: 3, prompt: "A 1000 kg car speeds up from 10 m/s to 20 m/s. Ignoring friction, the work done by the engine is:", options: ["50 kJ", "100 kJ", "150 kJ", "300 kJ"], correct: 2, explanation: "W = ΔKE = ½(1000)(20² − 10²) = ½(1000)(300) = 150,000 J = 150 kJ." },
  { id: "m1", topic: "momentum", difficulty: 1, prompt: "Momentum is defined as:", options: ["p = mv", "p = ½mv²", "p = Fd", "p = mgh"], correct: 0, explanation: "Momentum equals mass times velocity." },
  { id: "m2", topic: "momentum", difficulty: 1, prompt: "Impulse is equal to:", options: ["the object's total kinetic energy", "the change in an object's momentum", "the object's weight", "the coefficient of friction"], correct: 1, explanation: "Impulse (F·Δt) equals the change in momentum, Δp." },
  { id: "m3", topic: "momentum", difficulty: 2, prompt: "A 2 kg ball moving at 3 m/s hits a wall and stops. The magnitude of the impulse delivered to it is:", options: ["0.6 kg·m/s", "3 kg·m/s", "6 kg·m/s", "20 kg·m/s"], correct: 2, explanation: "Δp = mΔv = 2 × 3 = 6 kg·m/s." },
  { id: "m4", topic: "momentum", difficulty: 2, prompt: "In a perfectly inelastic collision, the two objects:", options: ["bounce apart with no energy loss", "stick together and move with a common velocity", "both stop completely", "conserve kinetic energy exactly"], correct: 1, explanation: "A perfectly inelastic collision is defined by the objects sticking together afterward." },
  { id: "m5", topic: "momentum", difficulty: 3, prompt: "A 3 kg cart at 4 m/s hits a stationary 1 kg cart; they stick together. Their common velocity afterward is:", options: ["2 m/s", "3 m/s", "4 m/s", "6 m/s"], correct: 1, explanation: "Conservation of momentum: (3×4 + 1×0)/(3+1) = 12/4 = 3 m/s." },
  { id: "s1", topic: "shm", difficulty: 1, prompt: "In simple harmonic motion, the restoring force is proportional to:", options: ["the object's speed", "the displacement from equilibrium", "time elapsed", "the object's mass only"], correct: 1, explanation: "SHM is defined by a restoring force proportional to (and opposing) displacement, as in Hooke's law." },
  { id: "s2", topic: "shm", difficulty: 1, prompt: "The period of a mass-spring system depends on:", options: ["amplitude and mass", "mass and spring constant", "amplitude only", "spring constant only"], correct: 1, explanation: "T = 2π√(m/k) — period depends on mass and spring constant, not amplitude." },
  { id: "s3", topic: "shm", difficulty: 2, prompt: "A spring (k = 200 N/m) holds a 2 kg mass. Its period is approximately:", options: ["0.63 s", "1.26 s", "0.10 s", "3.14 s"], correct: 0, explanation: "T = 2π√(m/k) = 2π√(2/200) = 2π(0.1) ≈ 0.63 s." },
  { id: "s4", topic: "shm", difficulty: 2, prompt: "At the equilibrium position, an oscillator's speed is:", options: ["zero", "maximum", "minimum but nonzero", "undefined"], correct: 1, explanation: "All the system's energy is kinetic at equilibrium, making speed maximum there." },
  { id: "s5", topic: "shm", difficulty: 3, prompt: "At maximum displacement (amplitude) in SHM, the acceleration is:", options: ["zero", "minimum", "maximum, directed toward equilibrium", "undefined"], correct: 2, explanation: "Restoring force — and therefore acceleration — is greatest at maximum displacement, pointing back toward equilibrium." },
];

// ---------------------------------------------------------------------------
// SUBJECT: AP Chemistry
// ---------------------------------------------------------------------------
const CHEM_TOPICS = [
  { id: "atomic", name: "Atomic Structure", prereqs: [] },
  { id: "stoich", name: "Stoichiometry", prereqs: ["atomic"] },
  { id: "bonding", name: "Bonding & Molecular Geometry", prereqs: ["atomic"] },
  { id: "thermo", name: "Thermochemistry", prereqs: ["stoich"] },
  { id: "equilibrium", name: "Equilibrium", prereqs: ["stoich", "bonding"] },
  { id: "acids-bases", name: "Acids & Bases", prereqs: ["equilibrium"] },
];
const CHEM_QUESTIONS = [
  { id: "at1", topic: "atomic", difficulty: 1, prompt: "The atomic number of an element equals its number of:", options: ["neutrons", "protons", "electrons only in ions", "protons plus neutrons"], correct: 1, explanation: "Atomic number is defined as the number of protons in the nucleus." },
  { id: "at2", topic: "atomic", difficulty: 1, prompt: "Electrons are located:", options: ["inside the nucleus", "outside the nucleus, in orbitals", "fused with protons", "only in ions"], correct: 1, explanation: "Electrons occupy orbitals/energy levels surrounding the nucleus." },
  { id: "at3", topic: "atomic", difficulty: 2, prompt: "Carbon-14 (mass number 14, atomic number 6) has how many neutrons?", options: ["6", "7", "8", "14"], correct: 2, explanation: "Neutrons = mass number − atomic number = 14 − 6 = 8." },
  { id: "at4", topic: "atomic", difficulty: 2, prompt: "The electron configuration of sodium (Na, Z=11) is:", options: ["1s²2s²2p⁶3s¹", "1s²2s²2p⁵", "1s²2s²2p⁶3s²", "1s²2s²2p⁶3p¹"], correct: 0, explanation: "Filling in order: 1s² 2s² 2p⁶ 3s¹ accounts for all 11 electrons." },
  { id: "at5", topic: "atomic", difficulty: 3, prompt: "According to the Aufbau principle, which sublevel fills right after 4s?", options: ["3d", "4p", "4d", "3p"], correct: 0, explanation: "Energy ordering places 3d just after 4s, before 4p." },
  { id: "st1", topic: "stoich", difficulty: 1, prompt: "Avogadro's number is the number of particles in:", options: ["one gram", "one mole", "one liter", "one atom"], correct: 1, explanation: "One mole of any substance contains 6.022 × 10²³ particles — Avogadro's number." },
  { id: "st2", topic: "stoich", difficulty: 1, prompt: "The molar mass of water (H₂O) is approximately:", options: ["16 g/mol", "18 g/mol", "20 g/mol", "34 g/mol"], correct: 1, explanation: "2(1.0) + 16.0 = 18.0 g/mol." },
  { id: "st3", topic: "stoich", difficulty: 2, prompt: "How many moles are in 44 g of CO₂ (molar mass 44 g/mol)?", options: ["0.5 mol", "1 mol", "2 mol", "4 mol"], correct: 1, explanation: "moles = mass / molar mass = 44/44 = 1 mol." },
  { id: "st4", topic: "stoich", difficulty: 2, prompt: "In 2H₂ + O₂ → 2H₂O, how many moles of H₂O form from 4 mol H₂ (excess O₂)?", options: ["2 mol", "4 mol", "8 mol", "1 mol"], correct: 1, explanation: "The H₂ : H₂O ratio is 2:2, i.e. 1:1, so 4 mol H₂ gives 4 mol H₂O." },
  { id: "st5", topic: "stoich", difficulty: 3, prompt: "For N₂ + 3H₂ → 2NH₃, with 2 mol N₂ and 3 mol H₂ available, the limiting reactant is:", options: ["N₂", "H₂", "neither — both run out together", "NH₃"], correct: 1, explanation: "2 mol N₂ would need 6 mol H₂, but only 3 mol H₂ is available, so H₂ runs out first." },
  { id: "b1", topic: "bonding", difficulty: 1, prompt: "Ionic bonds form through:", options: ["sharing of electrons", "transfer of electrons between atoms", "sharing of protons", "nuclear fusion"], correct: 1, explanation: "Ionic bonding involves one atom transferring electrons to another, forming ions." },
  { id: "b2", topic: "bonding", difficulty: 1, prompt: "Covalent bonds form through:", options: ["transfer of electrons", "sharing of electrons", "transfer of neutrons", "magnetic attraction"], correct: 1, explanation: "Covalent bonds involve atoms sharing pairs of electrons." },
  { id: "b3", topic: "bonding", difficulty: 2, prompt: "The molecular geometry of CH₄ is:", options: ["linear", "trigonal planar", "tetrahedral", "bent"], correct: 2, explanation: "Four bonding pairs and no lone pairs on carbon give a tetrahedral shape." },
  { id: "b4", topic: "bonding", difficulty: 2, prompt: "Which of these molecules is polar?", options: ["CO₂", "H₂O", "CH₄", "CCl₄"], correct: 1, explanation: "H₂O's bent shape and lone pairs create an uneven charge distribution, making it polar; the others are symmetric and nonpolar." },
  { id: "b5", topic: "bonding", difficulty: 3, prompt: "A central atom with 2 bonding pairs and 2 lone pairs (like in H₂O) has a molecular geometry of:", options: ["linear", "bent", "trigonal pyramidal", "tetrahedral"], correct: 1, explanation: "Two lone pairs push the bonding pairs together into a bent shape, even though the electron geometry is tetrahedral." },
  { id: "th1", topic: "thermo", difficulty: 1, prompt: "An exothermic reaction:", options: ["absorbs heat from surroundings", "releases heat to surroundings", "has no energy change", "only occurs in gases"], correct: 1, explanation: "Exothermic reactions release energy, usually as heat, to the surroundings." },
  { id: "th2", topic: "thermo", difficulty: 1, prompt: "A common unit for heat energy in chemistry is the:", options: ["newton", "joule", "mole", "pascal"], correct: 1, explanation: "The joule (J) is the standard SI unit of energy, including heat." },
  { id: "th3", topic: "thermo", difficulty: 2, prompt: "Heating 100 g of water (c = 4.18 J/g°C) from 20°C to 40°C requires about:", options: ["4.2 kJ", "8.4 kJ", "16.8 kJ", "2.0 kJ"], correct: 1, explanation: "q = mcΔT = 100 × 4.18 × 20 = 8360 J ≈ 8.4 kJ." },
  { id: "th4", topic: "thermo", difficulty: 2, prompt: "In an endothermic reaction, the enthalpy change ΔH is:", options: ["positive", "negative", "always zero", "undefined"], correct: 0, explanation: "Endothermic reactions absorb energy, giving a positive ΔH." },
  { id: "th5", topic: "thermo", difficulty: 3, prompt: "By Hess's law, if A→B has ΔH = +50 kJ and B→C has ΔH = −20 kJ, the overall ΔH for A→C is:", options: ["30 kJ", "70 kJ", "−30 kJ", "−70 kJ"], correct: 0, explanation: "Hess's law sums the steps: +50 + (−20) = +30 kJ." },
  { id: "eq1", topic: "equilibrium", difficulty: 1, prompt: "At chemical equilibrium:", options: ["all reaction stops", "the forward and reverse reaction rates are equal", "only products remain", "temperature must be constant zero"], correct: 1, explanation: "Equilibrium is a dynamic state where forward and reverse rates match, not where reactions stop." },
  { id: "eq2", topic: "equilibrium", difficulty: 1, prompt: "The equilibrium constant K is a ratio of:", options: ["reactants to products at the start", "product to reactant concentrations at equilibrium, raised to their coefficients", "reaction rate to time", "temperature to pressure"], correct: 1, explanation: "K compares equilibrium concentrations of products and reactants, each raised to their stoichiometric coefficients." },
  { id: "eq3", topic: "equilibrium", difficulty: 2, prompt: "By Le Chatelier's principle, increasing pressure on a gaseous equilibrium favors the side with:", options: ["more moles of gas", "fewer moles of gas", "no gas at all", "higher temperature"], correct: 1, explanation: "The system shifts to reduce moles of gas (and thus pressure), favoring the side with fewer gas moles." },
  { id: "eq4", topic: "equilibrium", difficulty: 2, prompt: "For N₂ + 3H₂ ⇌ 2NH₃, a very large K (K ≫ 1) means the equilibrium:", options: ["favors reactants", "favors products", "has no products or reactants", "is unaffected by concentration"], correct: 1, explanation: "A large K indicates that, at equilibrium, products dominate over reactants." },
  { id: "eq5", topic: "equilibrium", difficulty: 3, prompt: "Adding a catalyst to a reaction at equilibrium:", options: ["shifts equilibrium toward products", "shifts equilibrium toward reactants", "speeds up both directions equally without shifting equilibrium", "increases the value of K"], correct: 2, explanation: "Catalysts lower the activation energy for both directions equally, so equilibrium is reached faster but its position (and K) doesn't change." },
  { id: "ab1", topic: "acids-bases", difficulty: 1, prompt: "In the Brønsted-Lowry model, an acid is a substance that:", options: ["donates a proton", "accepts a proton", "donates electrons", "accepts electrons"], correct: 0, explanation: "Brønsted-Lowry acids are proton (H⁺) donors." },
  { id: "ab2", topic: "acids-bases", difficulty: 1, prompt: "A solution with pH = 3 is:", options: ["basic", "neutral", "acidic", "impossible"], correct: 2, explanation: "pH values below 7 indicate an acidic solution." },
  { id: "ab3", topic: "acids-bases", difficulty: 2, prompt: "If [H⁺] = 1 × 10⁻⁵ M, the pH is:", options: ["5", "9", "−5", "14"], correct: 0, explanation: "pH = −log[H⁺] = −log(10⁻⁵) = 5." },
  { id: "ab4", topic: "acids-bases", difficulty: 2, prompt: "A strong acid is one that:", options: ["has a low molar mass", "fully dissociates in water", "only partially dissociates", "cannot conduct electricity"], correct: 1, explanation: "Strong acids ionize completely in aqueous solution." },
  { id: "ab5", topic: "acids-bases", difficulty: 3, prompt: "For a weak acid HA, a larger Ka indicates:", options: ["a weaker acid", "a stronger acid, with more dissociation", "no dissociation at all", "a neutral solution"], correct: 1, explanation: "Ka measures the extent of dissociation — a larger Ka means more dissociation and a stronger acid." },
];

const SUBJECTS = {
  calc: { id: "calc", name: "AP Calculus AB", short: "Calc", accent: "#3A6EA5", Icon: Sigma, topics: CALC_TOPICS, questions: CALC_QUESTIONS },
  physics: { id: "physics", name: "AP Physics 1", short: "Physics", accent: "#8B5FBF", Icon: Atom, topics: PHYS_TOPICS, questions: PHYS_QUESTIONS },
  chem: { id: "chem", name: "AP Chemistry", short: "Chem", accent: "#3F8F76", Icon: FlaskConical, topics: CHEM_TOPICS, questions: CHEM_QUESTIONS },
};

// ---------------------------------------------------------------------------
// Adaptive engine (subject-agnostic)
// ---------------------------------------------------------------------------
function initialMastery(topics) {
  const m = {};
  topics.forEach((t) => {
    m[t.id] = { attempts: 0, correct: 0, estimate: t.prereqs.length === 0 ? 40 : 0 };
  });
  return m;
}

function getUnlocked(topics, mastery) {
  return topics.filter((t) => t.prereqs.every((p) => mastery[p].estimate >= UNLOCK_THRESHOLD));
}

function desiredDifficulty(estimate) {
  if (estimate < 40) return 1;
  if (estimate < 70) return 2;
  return 3;
}

function pickQuestion(topics, questions, mastery, recentIds) {
  const unlocked = getUnlocked(topics, mastery);
  const notMastered = unlocked.filter((t) => mastery[t.id].estimate < MASTERED_THRESHOLD);
  const pool = notMastered.length > 0 ? notMastered : unlocked;
  const target = [...pool].sort((a, b) => mastery[a.id].estimate - mastery[b.id].estimate)[0];
  if (!target) return null;

  const diff = desiredDifficulty(mastery[target.id].estimate);
  const topicQs = questions.filter((q) => q.topic === target.id);

  const rank = (q) => {
    let score = 0;
    if (q.difficulty === diff) score += 2;
    if (!recentIds.includes(q.id)) score += 1;
    return score;
  };
  const question = [...topicQs].sort((a, b) => rank(b) - rank(a))[0];

  const locked = topics.filter((t) => !unlocked.includes(t));
  const nextLocked = locked.find((t) => t.prereqs.includes(target.id));
  let reason = `Focusing on ${target.name} — your weakest unlocked topic at ${Math.round(mastery[target.id].estimate)}% mastery.`;
  const weakestPrereq = target.prereqs.length
    ? target.prereqs.reduce((a, b) => (mastery[a].estimate < mastery[b].estimate ? a : b))
    : null;
  if (weakestPrereq) {
    const prereqName = topics.find((t) => t.id === weakestPrereq).name;
    reason += ` ${prereqName} is strong enough (${Math.round(mastery[weakestPrereq].estimate)}%) to unlock it.`;
  }
  if (mastery[target.id].estimate >= MASTERED_THRESHOLD && nextLocked) {
    reason = `${target.name} is mastered — reviewing to keep it sharp while ${nextLocked.name} stays locked.`;
  }

  return { question, target, reason };
}

function makeSubjectState(subject) {
  const mastery = initialMastery(subject.topics);
  const current = pickQuestion(subject.topics, subject.questions, mastery, []);
  return { mastery, recentIds: [], current, selected: null, history: [] };
}

export default function AdaptivePrep() {
  const [subjectId, setSubjectId] = useState("calc");
  const [state, setState] = useState(() => {
    const init = {};
    Object.values(SUBJECTS).forEach((s) => {
      init[s.id] = makeSubjectState(s);
    });
    return init;
  });

  const subject = SUBJECTS[subjectId];
  const sub = state[subjectId];
  const unlockedIds = getUnlocked(subject.topics, sub.mastery).map((t) => t.id);

  const handleAnswer = (idx) => {
    setState((prev) => {
      const s = prev[subjectId];
      if (s.selected !== null || !s.current) return prev;
      const { question, target } = s.current;
      const correct = idx === question.correct;
      const t = s.mastery[target.id];
      const effect = correct ? question.difficulty * 8 : -((4 - question.difficulty) * 8);
      const newEstimate = clamp(t.estimate + effect, 0, 100);
      const newMastery = {
        ...s.mastery,
        [target.id]: { attempts: t.attempts + 1, correct: t.correct + (correct ? 1 : 0), estimate: newEstimate },
      };
      const newHistory = [{ topic: target.name, correct }, ...s.history].slice(0, 10);
      const newRecent = [question.id, ...s.recentIds].slice(0, 4);
      return {
        ...prev,
        [subjectId]: { ...s, mastery: newMastery, history: newHistory, recentIds: newRecent, selected: idx, current: { ...s.current, correct } },
      };
    });
  };

  const handleNext = () => {
    setState((prev) => {
      const s = prev[subjectId];
      const picked = pickQuestion(subject.topics, subject.questions, s.mastery, s.recentIds);
      return { ...prev, [subjectId]: { ...s, current: picked, selected: null } };
    });
  };

  const handleReset = () => {
    setState((prev) => ({ ...prev, [subjectId]: makeSubjectState(subject) }));
  };

  return (
    <div className="ap-root" style={{ "--accent": subject.accent }}>
      <style>{`
        @import url('https://fonts.googleapis.com/css2?family=Source+Serif+4:ital,wght@0,500;0,700;1,500&family=IBM+Plex+Sans:wght@400;500;600&family=IBM+Plex+Mono:wght@500;600&display=swap');

        .ap-root {
          --ink: #1D2B3A;
          --chalk: #F7F5F0;
          --grid: rgba(58, 110, 165, 0.16);
          --amber: #D8A23B;
          --good: #4C9A6A;
          --bad: #C1502E;
          --muted: #7C8FA6;
          font-family: 'IBM Plex Sans', sans-serif;
          color: var(--ink);
          background:
            linear-gradient(var(--grid) 1px, transparent 1px) 0 0 / 100% 28px,
            linear-gradient(90deg, var(--grid) 1px, transparent 1px) 0 0 / 28px 100%,
            var(--chalk);
          min-height: 100%;
          padding: 28px 20px 60px;
        }
        .ap-serif { font-family: 'Source Serif 4', serif; }
        .ap-mono { font-family: 'IBM Plex Mono', monospace; }

        .ap-wrap { max-width: 980px; margin: 0 auto; }

        .ap-header { display: flex; justify-content: space-between; align-items: flex-end; margin-bottom: 18px; flex-wrap: wrap; gap: 12px; }
        .ap-title { font-size: 30px; font-weight: 700; letter-spacing: -0.01em; }
        .ap-title .dot { color: var(--accent); transition: color 0.25s; }
        .ap-subtitle { color: var(--muted); font-size: 14px; margin-top: 4px; }
        .ap-reset {
          display: flex; align-items: center; gap: 6px;
          background: transparent; border: 1px solid var(--ink); color: var(--ink);
          padding: 7px 12px; font-size: 13px; font-family: 'IBM Plex Sans', sans-serif; font-weight: 500;
          cursor: pointer; border-radius: 2px;
        }
        .ap-reset:hover { background: var(--ink); color: var(--chalk); }

        .ap-tabs { display: flex; gap: 6px; margin-bottom: 20px; }
        .ap-tab {
          display: flex; align-items: center; gap: 7px;
          padding: 9px 16px 8px; font-size: 13px; font-weight: 500;
          font-family: 'IBM Plex Sans', sans-serif; cursor: pointer;
          background: rgba(255,254,251,0.6); border: 1px solid rgba(29,43,58,0.15); border-bottom: none;
          border-radius: 4px 4px 0 0; color: var(--muted); position: relative; top: 1px;
        }
        .ap-tab.active { background: #FFFEFB; color: var(--ink); border-bottom: 1px solid #FFFEFB; }
        .ap-tab.active .ap-tab-icon { color: var(--tab-accent); }
        .ap-tabs-underline { border-bottom: 1px solid rgba(29,43,58,0.15); margin-top: -1px; margin-bottom: 20px; }

        .ap-grid { display: grid; grid-template-columns: 280px 1fr; gap: 22px; align-items: start; }
        @media (max-width: 760px) { .ap-grid { grid-template-columns: 1fr; } }

        .ap-panel { background: #FFFEFB; border: 1px solid rgba(29,43,58,0.15); border-radius: 3px; padding: 18px; }
        .ap-panel-title { font-size: 11px; text-transform: uppercase; letter-spacing: 0.08em; color: var(--muted); font-weight: 600; margin-bottom: 14px; }

        .ap-topic-row { margin-bottom: 14px; }
        .ap-topic-row:last-child { margin-bottom: 0; }
        .ap-topic-label { display: flex; justify-content: space-between; align-items: center; font-size: 13px; margin-bottom: 5px; }
        .ap-topic-name { display: flex; align-items: center; gap: 6px; font-weight: 500; }
        .ap-topic-pct { font-size: 12px; }
        .ap-bar-track { height: 8px; background: rgba(29,43,58,0.08); border-radius: 2px; overflow: hidden; }
        .ap-bar-fill { height: 100%; border-radius: 2px; transition: width 0.5s ease, background 0.3s; }
        .ap-locked { opacity: 0.45; }
        .ap-prereq-note { font-size: 11px; color: var(--muted); margin-top: 3px; }

        .ap-qcard { min-height: 360px; display: flex; flex-direction: column; }
        .ap-qmeta { display: flex; justify-content: space-between; align-items: center; margin-bottom: 16px; }
        .ap-qtopic { font-size: 12px; text-transform: uppercase; letter-spacing: 0.08em; color: var(--accent); font-weight: 600; transition: color 0.25s; }
        .ap-dots { display: flex; gap: 4px; }
        .ap-dot { width: 7px; height: 7px; border-radius: 50%; background: rgba(29,43,58,0.15); }
        .ap-dot.on { background: var(--accent); transition: background 0.25s; }

        .ap-prompt { font-size: 22px; line-height: 1.4; margin-bottom: 22px; font-weight: 600; }

        .ap-options { display: flex; flex-direction: column; gap: 10px; }
        .ap-option {
          text-align: left; padding: 12px 14px; border: 1px solid rgba(29,43,58,0.2);
          background: transparent; border-radius: 2px; font-size: 15px; cursor: pointer;
          font-family: 'IBM Plex Sans', sans-serif; color: var(--ink); transition: border-color 0.15s, background 0.15s;
        }
        .ap-option:hover:not(:disabled) { border-color: var(--accent); background: rgba(29,43,58,0.04); }
        .ap-option:disabled { cursor: default; }
        .ap-option.correct { border-color: var(--good); background: rgba(76,154,106,0.12); }
        .ap-option.incorrect { border-color: var(--bad); background: rgba(193,80,46,0.1); }
        .ap-option-row { display: flex; justify-content: space-between; align-items: center; }

        .ap-explain { margin-top: 18px; padding: 12px 14px; background: rgba(29,43,58,0.04); border-left: 3px solid var(--accent); font-size: 14px; line-height: 1.5; }

        .ap-next { align-self: flex-start; margin-top: 18px; background: var(--ink); color: var(--chalk); border: none; padding: 10px 18px; font-size: 14px; font-weight: 500; border-radius: 2px; cursor: pointer; font-family: 'IBM Plex Sans', sans-serif; }
        .ap-next:hover { background: var(--accent); }

        .ap-note {
          margin-top: 18px; padding: 14px 16px; background: #FBF3DC;
          border: 1px dashed var(--amber); border-radius: 2px;
          font-family: 'Source Serif 4', serif; font-style: italic; font-size: 14px; line-height: 1.5;
          transform: rotate(-0.4deg);
          display: flex; gap: 10px; align-items: flex-start;
        }
        .ap-note svg { flex-shrink: 0; margin-top: 3px; color: var(--amber); }

        .ap-history { display: flex; gap: 6px; margin-top: 20px; flex-wrap: wrap; }
        .ap-hist-dot { width: 22px; height: 22px; border-radius: 50%; display: flex; align-items: center; justify-content: center; }
        .ap-hist-dot.good { background: rgba(76,154,106,0.18); color: var(--good); }
        .ap-hist-dot.bad { background: rgba(193,80,46,0.18); color: var(--bad); }

        .ap-mastered-msg { text-align: center; padding: 40px 20px; }
      `}</style>

      <div className="ap-wrap">
        <div className="ap-header">
          <div>
            <div className="ap-title ap-serif">AdaptivePrep<span className="dot">.</span></div>
            <div className="ap-subtitle">An adaptive AP practice engine — prototype</div>
          </div>
          <button className="ap-reset" onClick={handleReset}>
            <RotateCcw size={14} /> Reset {subject.short}
          </button>
        </div>

        <div className="ap-tabs">
          {Object.values(SUBJECTS).map((s) => {
            const Icon = s.Icon;
            return (
              <div
                key={s.id}
                className={`ap-tab ${s.id === subjectId ? "active" : ""}`}
                style={{ "--tab-accent": s.accent }}
                onClick={() => setSubjectId(s.id)}
              >
                <Icon size={14} className="ap-tab-icon" />
                {s.name}
              </div>
            );
          })}
        </div>
        <div className="ap-tabs-underline" />

        <div className="ap-grid">
          <div className="ap-panel">
            <div className="ap-panel-title">Knowledge Profile — {subject.short}</div>
            {subject.topics.map((t) => {
              const est = sub.mastery[t.id].estimate;
              const locked = !unlockedIds.includes(t.id);
              const color = est >= MASTERED_THRESHOLD ? "var(--good)" : est >= UNLOCK_THRESHOLD ? "var(--accent)" : "var(--bad)";
              return (
                <div className={`ap-topic-row ${locked ? "ap-locked" : ""}`} key={t.id}>
                  <div className="ap-topic-label">
                    <div className="ap-topic-name">
                      {locked && <Lock size={11} />}
                      {t.name}
                    </div>
                    <div className="ap-topic-pct ap-mono">{locked ? "—" : `${Math.round(est)}%`}</div>
                  </div>
                  <div className="ap-bar-track">
                    <div className="ap-bar-fill" style={{ width: `${locked ? 0 : est}%`, background: color }} />
                  </div>
                  {locked && (
                    <div className="ap-prereq-note">
                      Requires {t.prereqs.map((p) => subject.topics.find((x) => x.id === p).name).join(" & ")} ≥ {UNLOCK_THRESHOLD}%
                    </div>
                  )}
                </div>
              );
            })}
          </div>

          <div>
            <div className="ap-panel ap-qcard">
              {sub.current ? (
                <>
                  <div className="ap-qmeta">
                    <div className="ap-qtopic">{sub.current.target.name}</div>
                    <div className="ap-dots">
                      {[1, 2, 3].map((d) => (
                        <div key={d} className={`ap-dot ${d <= sub.current.question.difficulty ? "on" : ""}`} />
                      ))}
                    </div>
                  </div>
                  <div className="ap-prompt ap-serif">{sub.current.question.prompt}</div>
                  <div className="ap-options">
                    {sub.current.question.options.map((opt, idx) => {
                      let cls = "ap-option";
                      if (sub.selected !== null) {
                        if (idx === sub.current.question.correct) cls += " correct";
                        else if (idx === sub.selected) cls += " incorrect";
                      }
                      return (
                        <button key={idx} className={cls} disabled={sub.selected !== null} onClick={() => handleAnswer(idx)}>
                          <div className="ap-option-row">
                            <span>{opt}</span>
                            {sub.selected !== null && idx === sub.current.question.correct && <CheckCircle2 size={16} color="var(--good)" />}
                            {sub.selected !== null && idx === sub.selected && idx !== sub.current.question.correct && <XCircle size={16} color="var(--bad)" />}
                          </div>
                        </button>
                      );
                    })}
                  </div>

                  {sub.selected !== null && (
                    <>
                      <div className="ap-explain">{sub.current.question.explanation}</div>
                      <button className="ap-next" onClick={handleNext}>Next question →</button>
                    </>
                  )}

                  {sub.selected === null && (
                    <div className="ap-note">
                      <PenLine size={15} />
                      <span>{sub.current.reason}</span>
                    </div>
                  )}
                </>
              ) : (
                <div className="ap-mastered-msg ap-serif">
                  <div style={{ fontSize: 20, fontWeight: 700 }}>All available topics mastered 🎉</div>
                  <div style={{ color: "var(--muted)", fontFamily: "'IBM Plex Sans', sans-serif", fontSize: 14, marginTop: 8 }}>
                    Reset to practice again.
                  </div>
                </div>
              )}
            </div>

            {sub.history.length > 0 && (
              <div className="ap-history">
                {sub.history.map((h, i) => (
                  <div key={i} className={`ap-hist-dot ${h.correct ? "good" : "bad"}`} title={`${h.topic} — ${h.correct ? "correct" : "incorrect"}`}>
                    {h.correct ? <CheckCircle2 size={13} /> : <XCircle size={13} />}
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

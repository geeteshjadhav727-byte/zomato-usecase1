# Stitch UI Design Prompt — Zomato AI Recommender

Prompt for [Stitch](https://stitch.withgoogle.com/) to create the UI design for the Zomato AI Recommender use case.

---

Design a polished, responsive dark-theme web frontend for “Zomato AI Recommender,” an AI-powered restaurant recommendation app inspired by Zomato.

## Product

The user enters dining preferences. The app filters a real Zomato restaurant dataset, then an LLM ranks the matches and explains why each restaurant fits. The interface should feel like a premium food-discovery product: appetizing, calm, and easy to scan. It is a recommendation tool, with no cart, checkout, login, delivery tracking, or maps.

## Platform and layout

Create desktop screens at 1440px wide and matching mobile screens at 390px wide.

Desktop: a two-column layout. The left column is a preference panel about 400px wide. The right column shows recommendations.

Mobile: stack the preference form above the results. Keep controls full width and touch-friendly, with no horizontal scrolling.

Use a consistent top navigation bar on every screen.

## Visual system — dark theme only

- Page background: deep charcoal #0E0F12
- Elevated surfaces and cards: #17191F
- Inputs and nested panels: #1F222A
- Borders: subtle #2C303A
- Primary text: #F4F1EC
- Secondary text: #A7A39C
- Muted labels: #7C7973
- Primary accent: Zomato-inspired red #E23744
- Accent hover: #F04B58
- Rating gold: #F5B942
- Success / AI summary: muted green #3DDC97 on a dark green surface
- Warning: amber #F0B429
- Error: soft coral #FF6B6B

Typography: a clean modern sans-serif such as Inter or DM Sans. Headings are semibold. Body text is comfortable to read, with generous line height.

Cards use 16px corner radius, thin borders, and soft shadows. Avoid bright white panels, neon glows, heavy gradients, and clutter.

Use small food-related icons and optional warm, dimly lit food photography as subtle card accents. Keep text contrast high and readable on dark surfaces.

## Top bar

Left: a small red rounded mark with a fork-and-knife icon, then the wordmark “Zomato AI Recommender”.

Under or beside it, the short line “Personalized restaurant picks, ranked and explained by AI”.

Right: a status pill showing API health.

Healthy state: green dot and “API healthy · 51,704 restaurants”.

Unavailable state: red dot and “API unavailable”.

## Preference form

Panel title: “Your preferences”

Supporting text: “Tell us where, what, and how much you want to spend.”

Fields:

1. Location — searchable dropdown. Selected example: “Banashankari”. Helper text: “Bangalore locality from the dataset”. Include a search icon inside the field.
2. Budget — three segmented choices: Low, Medium, High. Medium is selected and highlighted in red.
3. Cuisine — searchable dropdown with “(any)” as an option. Selected example: “Italian”.
4. Minimum rating — slider from 0.0 to 5.0 in steps of 0.1. Current value: “4.0 ★”. Helper text: “Set to 0 to disable the rating filter”.
5. Additional preferences — multiline text area. Placeholder: “e.g. family-friendly, outdoor seating, quick service”.
6. Primary button, full width, red: “Get recommendations”.

Secondary settings, visually quieter, in a collapsible “Advanced options” section or a compact area under the form:

- Toggle: “Use LLM ranking”, on by default.
- Slider: “Number of results”, from 1 to 10, default 5.
- Text field: “API base URL”, value “http://127.0.0.1:8000”.

## Screens to generate

### 1. Initial state

Show the preference form filled with the example values above.

The results area shows a welcoming empty state:

Title: “Find your next meal”

Text: “Fill in your preferences and click Get recommendations.”

Add a subtle illustration of a plate or restaurant table suited to the dark background.

Show three small hint chips: “Location”, “Budget”, “Cuisine”.

### 2. Loading state

The submit button is disabled and reads “Finding restaurants…”.

Show a spinner and the text “Finding restaurants and ranking matches…”.

The results area contains skeleton cards matching the final recommendation-card layout, so the page does not jump.

Prevent the impression that the form can be submitted twice.

### 3. Recommendation results

Above the cards, show an AI summary banner with a sparkle icon:

“Here are the best Italian matches in Banashankari for a medium budget, chosen for strong ratings and a relaxed, family-friendly meal.”

Section heading: “Top 5 recommendations”.

Show a quiet metadata line: “15 candidates considered · Ranked by AI”.

Each recommendation is a dark card containing:

- A rank badge, such as “#1”, in red.
- Restaurant name.
- Cuisine.
- Rating with a gold star.
- Estimated cost, formatted as “₹600 for two”.
- Location with a pin icon.
- A labeled section, “Why this pick”, containing the AI-generated explanation.
- A text link, “View on Zomato”, with an external-link icon. Hide this link when no URL exists.

Use this sample content:

**#1 Onesta**

Cuisine: Pizza, Cafe, Italian

Rating: 4.6 ★

Estimated cost: ₹600 for two

Location: Banashankari

Why this pick: Onesta matches your Italian preference and medium budget, with a strong 4.6 rating and dishes that suit a relaxed meal for two.

Link: View on Zomato

**#2 Toscano**

Cuisine: Italian, Continental

Rating: 4.4 ★

Estimated cost: ₹1,200 for two

Location: Banashankari

Why this pick: Toscano offers authentic Italian plates and a comfortable dining setting, while staying within a medium-to-comfortable spend for two.

**#3 Little Italy**

Cuisine: Italian

Rating: 4.3 ★

Estimated cost: ₹800 for two

Location: Banashankari

Why this pick: Little Italy is a dependable Italian choice nearby, with a rating above your 4.0 minimum and a menu suited to sharing.

**#4 Pizza Bakery**

Cuisine: Pizza, Italian, Cafe

Rating: 4.5 ★

Estimated cost: ₹700 for two

Location: Banashankari

Why this pick: Pizza Bakery combines highly rated pizzas with cafe-style Italian food at a price that fits a medium budget.

**#5 Brik Oven**

Cuisine: Pizza, Italian

Rating: 4.2 ★

Estimated cost: ₹900 for two

Location: Banashankari

Why this pick: Brik Oven is a good fit if you want wood-fired pizza, with cuisine and pricing aligned to the preferences you entered.

Below the cards, include a collapsed disclosure labeled “Run details”, showing:

- candidates considered: 15
- LLM used: true
- fallback: false
- query: Banashankari, medium, Italian, minimum rating 4.0

Long restaurant names and explanations must wrap cleanly without breaking the card layout.

### 4. Heuristic fallback

Show the same recommendation cards.

Above them, show a subtle amber notice:

“Showing heuristic rankings — the LLM was unavailable or returned invalid output. Explanations may be simpler than usual.”

Metadata line: “15 candidates considered · Heuristic ranking”.

### 5. No matches

Show an empty-results panel with a muted search illustration.

Title: “No restaurants matched those filters.”

Text: “Try relaxing your search: broaden location spelling, lower the minimum rating, clear cuisine, or pick a different budget band.”

Heading: “Suggestions”

Bullets:

- Lower the minimum rating.
- Choose “(any)” for cuisine.
- Try a different budget.

### 6. Validation error

Show inline validation on the form without replacing the page.

Location field has a red border and the message “Location is required.”

The submit button remains available after the field is corrected.

### 7. API connection error

Top-bar status: “API unavailable”.

Show an error panel:

Title: “Cannot reach the recommendation service”

Text: “Check that the API is running at http://127.0.0.1:8000, then try again.”

Button: “Retry”.

Disable “Get recommendations” while the API is unavailable.

If recommendations fail after submission, show:

“Recommendation failed. Check the API and try again.”

### 8. Dropdown unavailable

If location or cuisine options cannot load, replace those dropdowns with free-text inputs.

Show a small note: “Suggestions could not be loaded. You can type a location or cuisine.”

### 9. Mobile

Design mobile versions of the initial state, loading state, results, empty state, and error state.

Stack cards vertically.

Keep rank, name, cuisine, rating, cost, location, explanation, and the Zomato link readable.

Keep the primary button easy to tap, at least 44px tall.

## Interaction and accessibility

Use visible focus rings in the accent red.

Selected budget segments must be distinguishable by more than color, using a filled background and clear label.

Icon-only controls need accessible labels.

Inputs have visible labels, not placeholders alone.

Explanations and restaurant text are plain text.

Maintain strong contrast between text and dark backgrounds.

## Output

Generate high-fidelity UI designs for all listed desktop and mobile states, using one consistent dark visual system and realistic sample content.

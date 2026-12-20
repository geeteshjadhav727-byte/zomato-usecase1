---
name: "Zomato AI Recommender"
description: "A calm, appetizing, dark-theme food discovery design system pairing deep charcoal surfaces with Zomato-inspired red accents and crisp tabular typography."
---

## Overview

Zomato AI Recommender is an AI-powered restaurant discovery web application designed to feel appetizing, calm, and effortless to scan. Built around a focused two-column workspace on desktop and a stacked, touch-friendly flow on mobile, it pairs deep charcoal surfaces with warm off-white typography and restrained Zomato red accents. The interface avoids bright white panels, neon glows, heavy gradients, and e-commerce clutter (no cart, checkout, login, or maps) so diners can focus entirely on preferences, AI-ranked matches, and clear explanations.

## Colors

The palette is strictly dark-mode only, anchored on a deep charcoal canvas (`#0E0F12`) with stepped elevated surfaces (`#17191F` and `#1F222A`) and subtle `#2C303A` hairline borders.

- **Primary Accent (`#E23744`) & Hover (`#F04B58`)**: Zomato-inspired red used for the brand mark, primary CTA, active budget segment, rank badges, and keyboard focus rings.
- **Surfaces & Text**: Warm off-white `#F4F1EC` primary text, `#A7A39C` secondary text, and `#7C7973` muted labels maintain high legibility without stark contrast halation.
- **Semantic & Rating**: Gold `#F5B942` for star ratings, muted green `#3DDC97` on `#102820` for AI summary and healthy API status, amber `#F0B429` on `#261F10` for heuristic fallback notices, and soft coral `#FF6B6B` on `#2A1416` for validation and connection errors.

```yaml
colors:
  surface: "#0E0F12"
  on-surface: "#F4F1EC"
  on-surface-variant: "#A7A39C"
  outline: "#7C7973"
  outline-variant: "#2C303A"
  surface-container: "#17191F"
  on-surface-container: "#F4F1EC"
  surface-container-high: "#1F222A"
  on-surface-container-high: "#F4F1EC"
  primary: "#E23744"
  on-primary: "#0C0D10"
  primary-hover: "#F04B58"
  brand-red: "#E23744"
  rating-gold: "#F5B942"
  success: "#3DDC97"
  success-container: "#102820"
  on-success-container: "#3DDC97"
  warning: "#F0B429"
  warning-container: "#261F10"
  on-warning-container: "#F0B429"
  error: "#FF6B6B"
  error-container: "#2A1416"
  on-error-container: "#FF6B6B"
```

## Typography

**DM Sans** leads headlines and section titles with semibold weight and tight tracking, while **Inter** handles form controls, restaurant metadata, and AI explanations with generous line height and `tabular-nums` alignment for ratings and costs.

```yaml
typography:
  display-md:
    fontFamily: "DM Sans"
    fontSize: 32px
    fontWeight: 600
    lineHeight: 40px
    letterSpacing: -0.5px
  display-md-mobile:
    fontFamily: "DM Sans"
    fontSize: 24px
    fontWeight: 600
    lineHeight: 32px
    letterSpacing: -0.25px
  headline-lg:
    fontFamily: "DM Sans"
    fontSize: 24px
    fontWeight: 600
    lineHeight: 32px
    letterSpacing: -0.25px
  headline-md:
    fontFamily: "DM Sans"
    fontSize: 20px
    fontWeight: 600
    lineHeight: 28px
    letterSpacing: -0.15px
  headline-sm:
    fontFamily: "DM Sans"
    fontSize: 18px
    fontWeight: 600
    lineHeight: 26px
    letterSpacing: 0px
  title-md:
    fontFamily: "Inter"
    fontSize: 16px
    fontWeight: 600
    lineHeight: 24px
    letterSpacing: 0px
  body-lg:
    fontFamily: "Inter"
    fontSize: 15px
    fontWeight: 400
    lineHeight: 24px
    letterSpacing: 0px
  body-md:
    fontFamily: "Inter"
    fontSize: 14px
    fontWeight: 400
    lineHeight: 22px
    letterSpacing: 0px
  label-lg:
    fontFamily: "Inter"
    fontSize: 14px
    fontWeight: 600
    lineHeight: 20px
    letterSpacing: 0px
  label-md:
    fontFamily: "Inter"
    fontSize: 13px
    fontWeight: 500
    lineHeight: 18px
    letterSpacing: 0px
  label-sm:
    fontFamily: "Inter"
    fontSize: 12px
    fontWeight: 500
    lineHeight: 16px
    letterSpacing: 0.2px
```

## Layout & Spacing

Desktop screens (1440px) use a centered max-width container (`1360px`) with a consistent top navigation bar and a two-column split: a `400px` fixed preference panel on the left and a fluid recommendation results column on the right, separated by a `24px` gutter. Mobile screens (390px) stack the preference panel above the results column with `16px` horizontal page padding and full-width, `>= 44px` tall touch targets.

```yaml
spacing:
  gutter-xs: 4px
  gutter-sm: 8px
  gutter-md: 12px
  gutter-lg: 16px
  gutter-xl: 24px
  section: 32px
  page-margin: 24px
```

## Elevation & Depth

Depth is communicated through **Tonal Layers** (`#0E0F12` canvas -> `#17191F` cards -> `#1F222A` inputs and nested explanation panels) paired with crisp `1px` `#2C303A` borders and soft, low-opacity dark shadows (`0 8px 24px rgba(0, 0, 0, 0.32)`). Never use bright white panels, neon glows, or glassmorphism blurs.

## Shapes

Cards and primary panels use a `16px` corner radius (`rounded-lg`), nested inputs and explanation boxes step down to `10px`–`12px` (`rounded-md` / `rounded`), and status pills use `9999px` (`rounded-full`).

```yaml
rounded:
  sm: 6px
  DEFAULT: 10px
  md: 12px
  lg: 16px
  xl: 20px
  full: 9999px
```

## Motion & Micro-interaction

Transitions are calm and responsive: interactive controls (buttons, segmented choices, inputs, links) respond in `120ms` on hover and focus, while collapsible disclosures and state banners enter smoothly over `200ms`. Focus rings use a visible `2px` `#E23744` outline with `2px` offset.

```yaml
motion:
  state-change:
    duration: 120ms
    delay: 0ms
    timingFunction: ease-out
  surface-enter:
    duration: 200ms
    delay: 0ms
    timingFunction: cubic-bezier(0.2, 0, 0, 1)
```

## Voice & Content Strategy

Copy is plain-spoken, helpful, and culinary-aware—never pushy or generic. Labels use sentence case ("Your preferences", "Get recommendations", "Why this pick"). Error states name the exact issue and the concrete next step ("Location is required.", "Check that the API is running at http://127.0.0.1:8000, then try again."). Costs always format in Indian Rupees for two ("₹600 for two") and ratings display one decimal place with a star ("4.6 ★").

## Components

Component implementations live as individual HTML sticker sheet files in
`components/`. Each file contains the canonical, styled HTML components with
`<!-- COMPONENT: name -->` comment markers. Read each file before use.

- **Banner** → `@components/banner.html` — `banner-info`, `banner-with-action`, `banner-dismissible`
- **Button** → `@components/button.html` — `button-primary`, `button-icon`, `button-with-icon`
- **Card** → `@components/card.html` — `card-elevated`, `card-action`, `card-interactive`, `card-interactive-2`
- **Input Field** → `@components/input-field.html` — `input-field-text`, `input-field-icon`
- **Typography** → `@components/typography.html` — `typography-display`, `typography-body`, `typography-label`

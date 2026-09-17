# CivicPulse mobile implementation plan

## Current structure

The repository contains a FastAPI modular-monolith in `backend/` and a static policy dashboard at the repository root. There was no React Native project, package manifest, navigation layer, or mobile environment configuration. The new Expo TypeScript application lives in `mobile/` so it can be built and deployed independently of the policy dashboard.

## Architecture

Expo Router provides protected onboarding, authentication, tab, report-flow, and detail routes. TanStack Query owns API data; Zustand owns the current report draft, offline outbox, locale, and non-sensitive app preferences. Access tokens live only in Expo SecureStore. The API client unwraps CivicPulse's `{ data, meta }` envelope and normalizes errors.

## Dependencies

The client uses Expo Router, React Query, Zustand, React Hook Form with Zod, SecureStore, AsyncStorage, NetInfo, Location, Image Picker, Image Manipulator, AV audio, FileSystem, and React Native Maps. All are selected for an Expo managed workflow; no provider credentials are bundled in the app.

## Screens and navigation

The onboarding route covers language and permission explanations. Authentication has sign-in and registration routes. Authenticated users use Home, My Reports, Nearby, and Profile tabs, with a dedicated multi-step report flow, receipt/status screen, report detail, and privacy explanation.

## API integration and assumptions

`src/api/` is the sole network boundary. It consumes `/api/v1/uploads`, `/requests`, `/requests/{id}`, `/requests/{id}/status`, `/hotspots`, and analytics endpoints. The companion backend additions provide `/auth/register`, `/auth/login`, `/auth/me`, and `/my/requests`. The app does not expose analyst or policymaker data; optional public-area endpoints degrade gracefully when unavailable.

## Permissions and offline behavior

Location, camera, media-library, and microphone access are requested only from the action that needs them and have manual fallbacks. Draft data and local media URIs persist in AsyncStorage. Failed submissions enter a visible outbox and retry when NetInfo reports a connection. Secure credentials are never stored in AsyncStorage.

## Implementation phases

1. Expo scaffold, theme, routes, environment, API boundary.
2. Localization, onboarding, secure session.
3. Home, report form, local drafts, location and photo evidence.
4. Voice recording, validated uploads, asynchronous status polling.
5. My Reports, details, nearby aggregated hotspots, profile and privacy.
6. Offline recovery, tests, type checking, device verification and production builds.

# Ch'aku product brief

## Purpose

Conjug is a free French-language reference and learning application for
Spanish and Italian conjugation. Public verb and grammar pages acquire users
through search; adaptive practice, lessons, and progress tracking help them
retain what they learn.

The primary audience is French middle-school and high-school students. School
levels may guide filters and suggested paths, but the linguistic domain is not
coupled to a specific curriculum.

## Version 2.0 outcome

Version 2.0.0 launches only when the complete Ch'aku foundation is available:

- 500 sourced and validated verbs in Spanish and Italian;
- server-rendered dictionary, tense, rule, and lesson pages;
- free-response and targeted multiple-choice exercises;
- FSRS scheduling and an explainable skill map;
- optional accounts with passwords and passkeys;
- migrated legacy accounts and cumulative XP;
- private progress, personal lists, goals, badges, and opt-in weekly ranking;
- a separate administration frontend for language packs, content, and media;
- installable PWA behavior, downloaded sessions, offline attempts, and push
  reminders;
- production deployment, backup, restore, migration, and rollback runbooks.

The interface is French at launch and modeled for future localization.

## Public experience

The primary home action is verb search. The main navigation contains
Dictionary, Lessons, Practice, and Progress. Mobile navigation uses a
contextual bottom bar.

Visitors can browse every public reference page and complete simple practice
without an account. Local storage is limited to preferences and the current
session. Accounts add durable history, adaptive scheduling, cross-device
synchronization, mastery goals, and gamification.

The answer evaluator ignores case and insignificant spacing, but accents and
linguistic form remain meaningful. It recognizes labeled regional variants
and explains radical, ending, rule, or irregularity when that analysis is
useful. Hints reduce the evidence credited toward mastery.

## Learning model

FSRS schedules recall items with a default 90 percent retention target. A
separate skill map aggregates evidence across tense, mode, person, group, and
linguistic rule. Recommendations show a simple reason and offer detailed
history and factors on request.

Cumulative legacy XP remains a ludic score and never initializes v2 mastery.
Badges reward skill, regularity, variety, and recovery from errors. Public
ranking is weekly and opt-in, shows only a pseudonym and system avatar, and
caps repetitive XP farming.

## Content and identity

The orange logo remains unchanged. The visual direction is modern and
educational, with light, dark, and system themes. Exercise interactions may
borrow established usability patterns from language-learning products without
copying their brand.

The llama is an omnipresent coach. Existing illustrations are reworked
manually into a consistent pixel-art sprite system. Motion is expressive by
default and has a complete reduced-motion fallback.

Language rules and executable datasets are reviewed in Git. Lessons and
editorial media use a versioned administration workflow with draft, preview,
publication, and restoration.

## Success measures

Launch acceptance requires:

- every golden linguistic case passing with no known critical principal-form
  defect;
- every legacy account and cumulative XP value reconciled;
- WCAG 2.2 AA conformance for critical paths;
- good Core Web Vitals at the mobile 75th percentile;
- verified backup restoration and full production rollback.

After launch, organic search impressions, indexed pages, and clicks are the
primary product measures. Learning retention and dictionary-to-practice
conversion are secondary diagnostic measures and must be aggregated without
personal tracking.

## Explicit exclusions from 2.0

- English and German language packs;
- teacher portals, classrooms, and assignments;
- friends, messaging, profiles with user-generated content, or direct social
  interaction;
- generative AI features;
- pronunciation audio;
- an officially supported public API;
- native mobile applications;
- user-uploaded avatars or files;
- advertising, subscriptions, premium entitlements, or sale of data.

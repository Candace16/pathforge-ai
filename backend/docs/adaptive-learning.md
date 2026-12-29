# Adaptive Learning & Mastery Replanning (Phase 7B)

## Overview

The PathForge AI system uses an Explainable Moving Average (EMA) model to track learner mastery over time, allowing learning paths to adapt automatically based on demonstrated competence.

## 1. Mastery Model

Mastery is tracked per-skill in `learner_skills`. When a learner submits an assessment score (0.0 to 1.0), the system updates their mastery based on the following rules:

### Initial Assessment
If it is the first time a skill is assessed:
- `new_mastery = assessment_score`
- `alpha = 1.0`

### Repeated Assessments (EMA)
For subsequent assessments:
- `alpha = max(0.15, 1.0 / (evidence_count + 1))`
- `new_mastery = (current_mastery * (1 - alpha)) + (assessment_score * alpha)`

### 24-Hour Decay
To prevent learners from "gaming" the system by rapidly retaking tests, `alpha` is halved for every attempt made in the last 24 hours.

## 2. Confidence & Evidence

Confidence grows logarithmically based on the volume of evidence:
- `confidence = 1.0 - (0.5 ^ evidence_count)`

This ensures the system is hesitant to replan drastically based on 1 low-confidence assessment, but reacts quickly when confidence is high.

## 3. Replanning Triggers

The system automatically triggers a path replanning if either of the following conditions is met:
1. **Target Crossed**: `previous_mastery < target_mastery` AND `new_mastery >= target_mastery`. The learner has mastered a skill they were learning.
2. **Significant Delta**: `abs(new_mastery - previous_mastery) >= 0.30` AND `confidence > 0.50`. The learner demonstrated a massive change in knowledge.

## 4. Path Versioning & Preservation

When a path is replanned, a new `LearningPath` version is created.
- Completed items are preserved.
- In-progress items are preserved *unless* the skill has been mastered.
- Skipped and completed resources are explicitly excluded from the newly generated future path items.
- The new path is appended with newly retrieved recommendations based on the updated learner context.

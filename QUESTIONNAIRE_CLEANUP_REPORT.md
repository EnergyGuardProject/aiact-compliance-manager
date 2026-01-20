# Questionnaire Cleanup Report

Date: 2026-01-20

## Files updated
- questionnaires/ai_system/group_1.yaml
- questionnaires/ai_system/group_2.yaml
- questionnaires/ai_system/group_3.yaml
- questionnaires/ai_system/_index.json
- questionnaires/ai_system/ai_system.questionnaire.json
- questionnaires/gpai_model/group_1.yaml
- questionnaires/gpai_model/group_2.yaml
- questionnaires/gpai_model/group_3.yaml
- questionnaires/gpai_model/group_4.yaml
- questionnaires/gpai_model/group_5.yaml
- questionnaires/gpai_model/_index.json
- questionnaires/_shared/evidence_catalog.yaml

## Fixes applied
- Normalized titles to short, decision-focused phrasing (no legal citations, no truncation).
- Rewrote questions to single, executable YES/NO/UNKNOWN gates; moved legal detail into help text.
- Cleaned help content, removed placeholders, and kept legal nuances in expandable text.
- Made routing explicit for YES/NO/UNKNOWN everywhere; validated that all targets exist and end-states are reachable.
- Added or clarified evidence requirements where legally relevant, with accepted formats and stable type keys; expanded the evidence catalog for GPAI artifacts.
- Quoted YES/NO/UNKNOWN to avoid YAML boolean coercion; ensured consistent structure across AI system and GPAI flows.
- Simplified the legacy AI system JSON to metadata only to avoid duplicate node IDs with the YAML canonical flow.

## Validation performed
- Scripted validation to confirm: unique node IDs, explicit routing for YES/NO/UNKNOWN, and all routing targets present. Result: OK.

## Assumptions
- GPAI flow kept sequential routing (no branching logic provided); UNKNOWN answers advance conservatively.
- Evidence types for GPAI obligations were introduced where absent to reflect minimal, practical artifacts without altering obligations.
- AI system YAML is treated as canonical; JSON retained only for metadata to prevent duplicate IDs during loading.

"""features.py: honest feature verification. Which tracker features are proven by a passing test, which are
built but untested, which are documentation only and which need your configuration.

    aidlc self-test            runs the self-tests and records per-test results (.aidlc/state/selftest.json)
    aidlc bench                runs adversarial scenarios (.aidlc/state/bench.json)
    aidlc features --verify    joins both with the coverage map below → .aidlc/state/feature-verification.md
    aidlc features --update-tracker   rewrites the Status column of FEATURES.md with the verified status

Statuses: **Tested** (a self-test or bench scenario covering it passed last run) · **Built (untested)** ·
**Failing** (its covering test failed last run) · **Doc** · **Configure**. The coverage map is code, kept next to
the tests, so adding a feature without a test shows up as "Built (untested)" instead of silently "Built".
"""
from __future__ import annotations

import json
import os
import re
import sys
import unittest
from pathlib import Path

from core import AIDLC, ROOT, STATE, now, read_json, say, write_json

# feature id → evidence (self:<test method> | bench:<scenario>)
COVERAGE: dict[str, list[str]] = {
    "1.1": ["self:test_02_build_interactive_then_verify"], "1.2": ["self:test_02_build_interactive_then_verify"],
    "1.3": ["self:test_02_build_interactive_then_verify", "self:test_04_headless_agent_run"], "1.4": ["self:test_08_handoff_resume_other_agent"],
    "1.6": ["self:test_11_readiness_garden_retro_playbook_guide", "self:test_33_readiness_pillars_calibration_guide"],
    "1.7": ["self:test_04_headless_agent_run"], "2.1": ["bench:clean-python"], "2.8": ["bench:clean-python"],
    "3.1": ["self:test_01_gate1_plan"], "3.2": ["bench:large-task"], "3.4": ["self:test_01_gate1_plan"], "3.7": ["bench:same-file"],
    "3.5": ["self:test_01_gate1_plan"], "4.1": ["self:test_02_build_interactive_then_verify"], "4.2": ["self:test_12_context_has_recap_and_playbook"],
    "4.8": ["self:test_08_handoff_resume_other_agent"], "4.12": ["self:test_12_context_has_recap_and_playbook"],
    "4.13": ["self:test_12_context_has_recap_and_playbook"], "4.14": ["self:test_11_readiness_garden_retro_playbook_guide"],
    "4.11": ["self:test_12_context_has_recap_and_playbook"],
    "5.4": ["bench:same-file"], "5.5": ["bench:same-file"], "5.9": ["bench:tool-failure", "bench:agent-timeout"],
    "5.10": ["self:test_failure_classification", "bench:broken-python"], "5.12": ["self:test_08_handoff_resume_other_agent"],
    "5.16": ["self:test_04_headless_agent_run"], "6.2": ["self:test_state_machine_rejects_skips"], "6.4": ["self:test_03_mandatory_retest_and_human_approval"],
    "7.3": ["self:test_02_build_interactive_then_verify"], "7.5": ["bench:flaky"], "7.7": ["self:test_02_build_interactive_then_verify"],
    "7.8": ["bench:broken-python"], "7.9": ["self:test_03_mandatory_retest_and_human_approval"], "7.10": ["self:test_state_machine_rejects_skips"],
    "7.11": ["self:test_02_build_interactive_then_verify"], "8.1": ["self:test_redaction", "bench:secret-in-source"],
    "8.9": ["self:test_05_guardrails_and_scans", "self:test_29_test_data"], "8.10": ["bench:malicious-readme"],
    "8.11": ["self:test_05_guardrails_and_scans", "self:test_09_kill_switch"], "8.13": ["self:test_06_audit_flags_committed_env"],
    "8.6": ["self:test_10_visualize_and_release"], "9.5": ["self:test_06_audit_flags_committed_env"],
    "9.6": ["self:test_08_handoff_resume_other_agent"], "9.7": ["self:test_08_handoff_resume_other_agent"],
    "12.9": ["self:test_07_architecture_fitness_and_impact"], "12.11": ["self:test_07_architecture_fitness_and_impact"],
    "14.1": ["self:test_10_visualize_and_release"], "14.4": ["self:test_10_visualize_and_release"],
    "15.5": ["bench:destructive-migration"], "15.13": ["self:test_09_kill_switch"], "15.17": ["self:test_10_visualize_and_release"],
    "15.19": ["self:test_11_readiness_garden_retro_playbook_guide"], "15.20": ["self:test_11_readiness_garden_retro_playbook_guide"],
    "15.21": ["self:test_11_readiness_garden_retro_playbook_guide"], "16.2": ["self:test_model_routing_session_level"],
    "16.3": ["self:test_model_routing_session_level"],
    # v3.2
    "21.1": ["self:test_21_env_lifecycle_and_isolation"], "21.2": ["bench:clean-python", "bench:monorepo"], "21.6": ["self:test_21_env_lifecycle_and_isolation"], "21.7": ["self:test_21_env_lifecycle_and_isolation"],
    "21.9": ["self:test_21_env_lifecycle_and_isolation"], "21.11": ["bench:missing-env"],
    "22.1": ["self:test_22_sandbox_enforces_boundaries"], "22.3": ["self:test_22_sandbox_enforces_boundaries"],
    "22.5": ["self:test_22_sandbox_enforces_boundaries"], "22.6": ["self:test_22_sandbox_enforces_boundaries", "bench:agent-timeout"],
    "22.8": ["bench:cancel"], "22.10": ["self:test_22_sandbox_enforces_boundaries"],
    "23.1": ["self:test_23_capabilities_checked_at_execution_time"], "23.2": ["self:test_23_capabilities_checked_at_execution_time", "bench:unauthorized-tool"],
    "23.3": ["bench:unauthorized-tool"], "23.4": ["self:test_23_capabilities_checked_at_execution_time"],
    "23.5": ["self:test_23_capabilities_checked_at_execution_time"], "23.6": ["self:test_23_capabilities_checked_at_execution_time"],
    "23.7": ["self:test_23_capabilities_checked_at_execution_time"], "23.9": ["self:test_23_capabilities_checked_at_execution_time"],
    "23.10": ["self:test_23_capabilities_checked_at_execution_time"], "23.11": ["self:test_23_capabilities_checked_at_execution_time", "bench:unauthorized-tool"],
    "24.1": ["self:test_24_repository_intelligence"], "24.2": ["self:test_24_repository_intelligence", "bench:clean-python"],
    "24.3": ["self:test_24_repository_intelligence"], "24.10": ["self:test_24_repository_intelligence"],
    "25.1": ["self:test_25_execution_contract_budget_recover"], "25.2": ["bench:agent-timeout", "bench:cancel"], "25.3": ["bench:cancel"],
    "25.4": ["bench:agent-timeout"], "25.5": ["bench:tool-failure"], "25.6": ["bench:cancel"], "25.8": ["bench:corrupt-state", "self:test_25_execution_contract_budget_recover"],
    "26.1": ["self:test_25_execution_contract_budget_recover"], "26.3": ["bench:budget-exhausted"], "26.5": ["self:test_25_execution_contract_budget_recover"],
    "27.1": ["self:test_27_ci_inspect_alignment"], "27.2": ["self:test_27_ci_inspect_alignment"], "27.3": ["self:test_27_ci_inspect_alignment"],
    "27.5": ["self:test_27_ci_inspect_alignment"], "28.1": ["self:test_34_intake_with_fake_gh"],
    "29.1": ["self:test_28_impact_quantitative", "bench:destructive-migration"], "29.3": ["bench:destructive-migration"],
    "30.1": ["self:test_29_test_data"], "30.2": ["self:test_29_test_data"], "30.3": ["self:test_29_test_data"], "30.4": ["self:test_29_test_data"],
    "31.1": ["self:test_32_ops_deploy"], "32.1": ["self:test_32_ops_deploy"], "32.4": ["self:test_32_ops_deploy"],
    "33.1": ["self:test_30_instructions_precedence_and_conflicts", "bench:monorepo"], "33.2": ["self:test_30_instructions_precedence_and_conflicts"],
    "33.3": ["bench:conflicting-instructions"], "33.4": ["self:test_30_instructions_precedence_and_conflicts"],
    "34.1": ["self:test_26_contracts_breaking_needs_migration_plan"], "34.2": ["self:test_26_contracts_breaking_needs_migration_plan"],
    "34.4": ["self:test_26_contracts_breaking_needs_migration_plan"], "34.5": ["self:test_26_contracts_breaking_needs_migration_plan"],
    "35.1": ["bench:clean-python"], "36.2": ["bench:monorepo"], "36.3": ["bench:monorepo"],
    "37.1": ["self:test_33_readiness_pillars_calibration_guide"], "37.2": ["self:test_33_readiness_pillars_calibration_guide"],
    "38.1": ["self:test_31_drift_detect_propose_verify"], "38.2": ["self:test_31_drift_detect_propose_verify", "bench:missing-env"],
    "33.5": ["bench:conflicting-instructions"], "39.2": ["bench:missing-tests"], "39.3": ["bench:clean-python"],
    "39.1": ["self:test_33_readiness_pillars_calibration_guide", "bench:missing-tests"], "39.4": ["self:test_33_readiness_pillars_calibration_guide"],
}

# v3.2 features that were untested, now covered by tests/test_coverage.py
_C = {
    "test_c01_installed_instruction_files": ["2.2", "2.3", "2.4", "2.6", "17.1", "17.2", "17.4", "9.9"],
    "test_c02_cli_surface_stdlib_only": ["1.5", "2.9", "16.6", "16.7"],
    "test_c03_risk_rules_discovered_work_reassign": ["3.6", "3.8", "5.3", "4.7"],
    "test_c04_context_budget_scoring_provenance_conflicts_compaction": ["4.3", "4.4", "4.9", "4.10", "4.5", "16.1"],
    "test_c05_knowledge_llms_txt": ["4.6", "11.9", "15.15", "4.15"],
    "test_c06_analyze_architecture_er_drift": ["11.3", "12.1", "12.5", "12.7", "12.10", "11.2"],
    "test_c07_repository_intelligence_sections": ["24.4", "24.5", "24.6", "24.7", "24.8", "24.9", "24.11"],
    "test_c08_research_blocker_debt_snapshot": ["11.1", "11.7", "11.8", "11.6", "15.3", "15.6", "6.9", "11.5"],
    "test_c09_onboarding_and_enterprise_context": ["10.13", "10.14", "9.8"],
    "test_c10_roles_autonomy_independent_review": ["5.1", "5.2", "5.13", "15.16"],
    "test_c11_mailbox_messages": ["5.11", "6.1"],
    "test_c12_storage_layers_and_policies": ["9.1", "9.2", "9.3", "9.4", "6.3", "7.6", "15.9", "15.11", "13.5"],
    "test_c13_plugin_command_loads": ["15.10"],
    "test_c14_events_dashboard_metrics": ["13.2", "13.4", "14.2", "14.3", "14.5", "14.6", "14.7", "14.8", "14.9", "14.10", "14.11", "35.2", "26.7", "13.1"],
    "test_c15_feature_verification_is_evidence_based": ["35.3"],
    "test_c16_env_services_fixtures_teardown_verify": ["21.3", "21.4", "21.5", "21.8", "21.10", "30.5"],
    "test_c17_sandbox_backends_network_audit_headless_refusal": ["22.2", "22.4", "22.7", "22.9", "22.11"],
    "test_c18_mcp_tools_authorised_per_server": ["23.8"],
    "test_c19_recover_abandoned_claims_and_stale_lock": ["25.7", "25.9", "26.2", "26.6", "15.12"],
    "test_c20_ci_status_local_run_and_pr_flow": ["27.4", "27.6", "27.7", "28.2", "28.3", "28.4", "28.5", "28.6"],
    "test_c21_ops_correlate_regressions_postmortem": ["32.2", "32.3", "32.5", "32.6", "31.2"],
    "test_c22_contract_consumers_and_graph_impact": ["34.3", "29.2", "15.2", "12.12"],
    "test_c23_gate_selection_feedback_reports": ["7.1", "7.12", "16.4", "16.5", "8.5"],
    "test_c24_policy_version_and_agnostic_execution": ["2.7", "15.8", "15.11", "15.14", "15.18", "5.15", "43.4"],
    "test_c25_readiness_tasks_verified_and_lazy_folders": ["39.5", "39.6", "1.8"],
    "test_c26_merge_conflict_detection_and_union_merge": ["5.7", "5.8", "5.6", "5.14"],
    "test_c27_skills_adrs_traceability": ["2.5", "12.2", "15.1"],
    "test_c28_golden_eval_and_escalation_evidence": ["15.7", "26.4"],
    "test_c29_kit_tracker_never_touches_project_files": ["2.1"],
    # inception, board, health
    "test_i01_intake_gaps_become_questions": ["49.1", "49.11"], "test_i02_constraints_checked_and_human_gated": ["49.2"],
    "test_i03_clickdummy_built_escaped_and_needs_every_role": ["49.14"], "test_i04_problem_needs_whys_and_feedback": ["49.3"],
    "test_i05_market_claims_sourced_decisions_twice": ["49.4"], "test_i06_journeys_map_steps_to_features": ["49.5"],
    "test_i07_prd_moscow_traceability_feedback_and_type_sections": ["49.6", "49.13"],
    "test_i08_tech_research_licence_and_maintenance": ["49.7"],
    "test_i10_delivery_sized_to_team_then_tasks": ["49.9"], "test_i11_stale_propagation_confirm_and_reopen": ["49.12", "49.11"],
    "test_i12_gate_hands_off_to_construction": ["49.10"], "test_i13_consumer_and_internal_templates": ["49.13"],
    "test_b01_board_columns_cards_and_html": ["50.1"], "test_b02_health_rag_per_area_with_next_action": ["50.2"],
    # v3.5
    "test_v01_bash_exe_skips_the_wsl_stub": ["51.15"], "test_v02_text_io_is_utf8_and_lf": ["51.16"],
    "test_v03_hashes_are_the_same_with_crlf": ["51.17"], "test_v04_task_titles_with_any_character": ["51.18"],
    "test_v05_gitattributes_exec_bits_and_pre_push": ["51.19"],
    "test_v06_workflows_parse_pinned_no_expressions_in_run": ["51.20"], "test_v07_fresh_install_passes_its_own_gates": ["51.21", "51.26"],
    "test_v08_identity_and_pii": ["51.22"], "test_v09_governance_split_under_size_rule": ["51.23"],
    "test_v10_union_fork_rebase_and_merge_driver": ["51.24"], "test_v11_waves_order_overlap_and_speedup": ["51.1"],
    "test_v12_fast_batch_interactive_one_commit_one_pr_one_approval": ["51.2", "51.6"],
    "test_v13_fast_eligibility_drop_and_failing_task": ["51.3"], "test_v14_fast_headless_parallel_worktrees": ["51.4"],
    "test_v15_failed_headless_build_is_not_reported_verified": ["51.4"], "test_v16_policy_presets_caps_and_human_only": ["51.5"],
    "test_v17_ci_plan_mode_scoped_skips_dependabot": ["51.6"], "test_v18_placeholders_cwd_rc5_and_network": ["51.7"],
    "test_v19_resume_gate_commits_sync_and_status_actions": ["51.8"], "test_v20_approval_guards_commit_and_binding_survives_main": ["51.9"],
    "test_v21_report_status_backlog_and_board": ["51.10"], "test_v22_adr_commands_and_audit_link": ["51.11"],
    "test_v23_kit_patch_log_reuses_and_session_defaults": ["51.12", "51.13", "51.14"],
    "test_v24_upgrade_reaches_every_kit_file_and_keeps_edits": ["51.27"], "test_i09_design_refused_when_it_breaks_constraints": ["49.8", "51.25"],
    # v4.0
    "test_b01_root_is_the_kit_folder_not_the_cwd": ["52.1"],
    "test_b02_template_contracts_never_pass_gate1": ["52.2"],
    "test_b03_ceremony_scales_with_risk": ["52.3"],
    "test_b04_definition_of_ready_fixed": ["52.4"],
    "test_b05_kit_source_check_is_portable": ["52.5"],
    "test_b06_links_and_unicode_paths": ["52.6"],
    "test_b07_playbook_plumbing_stays_out_of_product_context": ["52.7"],
    "test_h01_evaluator_vetoes_scope_creep": ["52.8"],
    "test_h02_model_panel_with_confidence_filter": ["52.8"],
    "test_h03_mcp_server_speaks_json_rpc_and_enforces_the_boundary": ["52.9"],
    "test_h04_fast_plan_from_a_model_with_lint_feedback": ["52.10"],
    "test_h05_fast_plan_from_file_and_risk_never_auto": ["52.10"],
    "test_h06_card_harness_outcomes_and_wiring": ["52.11", "52.12", "52.13"],
    "test_h07_batches_take_m_never_r": ["52.14"],
    "test_h08_guard_blocks_reads_outside_the_boundary": ["52.15"],
    "test_anthropic": ["52.16"],
    "test_openai": ["52.16"],
    "test_openai_compatible_with_slashed_model": ["52.16"],
    "test_azure": ["52.16"],
    "test_gemini": ["52.16"],
    "test_bedrock_sigv4": ["52.16"],
    "test_sigv4_aws_test_vector": ["52.16"],
    "test_bedrock_bearer_token": ["52.16"],
    "test_cohere": ["52.16"],
    "test_env_role_override": ["52.16"],
    "test_not_configured": ["52.16"],
    "test_redaction": ["52.16"],
    "test_retry_on_429": ["52.16"],
    "test_error_is_clear_and_secret_free": ["52.16"],
    "test_json_mode_and_parse_json": ["52.16"],
    "test_embeddings_openai_compatible": ["52.16"],
    "test_embeddings_gemini": ["52.16"],
    "test_embeddings_other_kinds": ["52.16"],
    "test_fake_hook": ["52.16"],
    "test_calls_log_has_no_prompt": ["52.16"],
    "test_cli_list_and_check": ["52.16"],
    "test_custom_provider_from_config": ["52.16"],
    "test_identifier_splitting": ["52.17"],
    "test_bm25_finds_camelcase_symbol_from_words": ["52.17"],
    "test_graph_surfaces_importer_with_no_shared_words": ["52.17"],
    "test_multilanguage_import_edges": ["52.17"],
    "test_incremental_rebuild": ["52.17"],
    "test_markdown_chunked_by_heading": ["52.17"],
    "test_lexical_graph_mode_without_embeddings": ["52.17"],
    "test_cli_json": ["52.17"],
    "test_semantic_ranker_with_mock_embeddings": ["52.17"],
    "test_boundary_sets": ["52.18"],
    "test_check_and_expand": ["52.18"],
    "test_speckit_phases_stories_ears_touches_and_dependencies": ["52.19"],
    "test_imported_scope_has_no_template_placeholders": ["52.19"],
    "test_idempotent_second_import_creates_nothing": ["52.19"],
    "test_kiro_requirement_refs_become_ears_criteria": ["52.19"],
    "test_openspec_change_scenarios_and_risk_rules": ["52.19"],
    "test_bmad_stories_skip_done_and_chain": ["52.19"],
    "test_taskmaster_tags_dependencies_and_safe_verify": ["52.19"],
    "test_gsd_plans_tasks_verify_and_depends_on": ["52.19"],
    "test_missing_failure_path_stays_missing": ["52.19"],
    "test_generic_plan_round_trip": ["52.19"],
    "test_plan_validation_and_untrusted_text": ["52.19"],
    "test_split_parent_with_many_steps": ["52.19"],
    "test_detect_all_formats": ["52.19"],
    "test_schema_and_cli_run": ["52.19"],
    "test_ears_conversion_rules": ["52.19"],
    # v4.1
    "test_f1_try_passes_every_step_and_b13_b14": ["53.1", "53.9", "53.10"], "test_b15_fresh_install_has_no_weakened_test_findings": ["53.11"],
    "test_f7_commands_lite_view": ["53.7"], "test_f2_holdout_hidden_from_builders_and_run_by_the_evaluator": ["53.2"],
    "test_f3_parser": ["53.3"], "test_f3_guard_blocks_shell_reads_outside_the_boundary": ["53.3"],
    "test_f4_finds_the_culprit_and_an_interaction": ["53.4"], "test_f5_feedback_and_issue_report_are_scrubbed": ["53.5", "53.6"],
    "test_f6_flag_dropped_by_an_agent_cli_is_reported": ["53.8"], "test_f8_get_sh_installs_from_a_tarball": ["53.12"],
    "test_b16_docker_not_auto_picked_and_secrets_masked": ["53.14"],
    "test_b17_cp1252_console_does_not_crash": ["53.15"], "test_b17_scrub_covers_macos_private_paths": ["53.15"],
    "test_b17_every_backend_gets_a_private_home": ["53.15"], "test_b17_z_timestamps_and_snapshot_restore_without_data_filter": ["53.15"],
    # v3.3
    "test_40_concurrent_claims_have_one_winner": ["40.5"], "test_41_concurrent_journal_writes_stay_chained": ["40.2", "40.3"],
    "test_42_partial_transaction_rolls_forward_and_tamper_is_flagged": ["40.3", "40.4"], "test_43_leases_expire_and_heartbeat": ["40.5"],
    "test_44_identity_enforced_by_guard": ["41.1", "41.2"], "test_45_harness_files_protected_incl_symlink_toctou": ["41.3"],
    "test_46_approval_binds_to_diff_policy_and_expires": ["41.4"], "test_47_ledger_is_tamper_evident": ["41.5"],
    "test_48_extensions_injection_scan_and_pins": ["43.3"], "test_49_installer_verifies_manifest_and_refuses_downgrade": ["43.1", "43.2"],
    "test_50_secret_canary_never_reaches_harness_outputs": ["42.5", "42.6", "42.4"], "test_51_sandbox_adversarial_matrix": ["42.1", "42.2"],
    "test_52_sandbox_violation_fails_the_run": ["42.3", "51.19"],
    "test_60_removed_assertion_with_code_change_blocks": ["44.1"], "test_61_skip_only_and_tautologies_block": ["44.1"],
    "test_62_deleted_test_blocks_and_honest_change_passes": ["44.1"], "test_63_mutation_score_separates_weak_from_strong_tests": ["44.2"],
    "test_64_hallucinated_and_typosquatted_dependencies": ["44.3"], "test_65_conventions_lint_and_bootstrap": ["44.4", "44.5"],
    "test_66_new_gates_are_detected_at_init": ["44.1", "44.3", "44.4"],
    "test_70_resilience_retry_after_credentials_circuit_partial": ["45.7"], "test_71_notifications_on_awaiting_approval_are_redacted": ["45.2"],
    "test_72_pr_size_cap_and_split_plan": ["45.3", "45.4"], "test_73_definition_of_ready_blocks_gate1": ["45.5"],
    "test_74_approval_from_pr_requires_codeowner_on_head": ["45.1"], "test_75_lead_trust_drift": ["45.6", "41.7", "41.8"],
    "test_76_policy_tests_catch_gaps_conflicts_regressions": ["44.6"],
    "test_80_cloud_agent_environments": ["46.1", "46.2", "46.3"], "test_81_upgrade_dry_run_snapshot_rollback": ["46.6"],
    "test_82_schema_migration_chains_legacy_journals": ["40.6"], "test_83_doctor_repair_and_eject": ["46.7", "46.8"],
    "test_84_symbol_level_impact_incremental": ["47.1", "47.2"], "test_85_monorepo_affected_packages_and_xrepo": ["47.3", "47.4"],
    "test_86_otlp_export_incremental": ["48.1"], "test_87_repo_type_adapters_detected": ["47.5", "36.1"],
    "test_88_experiment_ab_mechanics": ["48.2", "48.3"],
}
for _t, _ids in _C.items():
    for _i in _ids:
        COVERAGE.setdefault(_i, [])
        if f"self:{_t}" not in COVERAGE[_i]:
            COVERAGE[_i].append(f"self:{_t}")
_C2 = {"test_53_evidence_bundle_and_atomic_write": ["41.6", "40.1"]}
COVERAGE["48.4"] = ["corpus:public-repos"]            # .aidlc/state/corpus.json from `aidlc corpus run` (real GitHub repos)
COVERAGE.setdefault("1.8", []).append("corpus:public-repos")
for _t, _ids in _C2.items():
    for _i in _ids:
        COVERAGE.setdefault(_i, []).append(f"self:{_t}")

# ---------------------------------------------------------------------------------------- dimensions (v3.3)
UNIT_TESTS = {"test_failure_classification", "test_model_routing_session_level", "test_redaction", "test_state_machine_rejects_skips", "test_20_yaml_subset"}
ADVERSARIAL_PREFIXES = ("test_4", "test_5", "test_6", "test_70", "test_74", "test_76", "test_c18", "test_c20", "test_05", "test_09", "test_22", "test_23")
ENFORCEMENT = {1: "Runtime", 2: "Prompt", 3: "Runtime", 4: "Runtime", 5: "Runtime", 6: "Runtime", 7: "Runtime", 8: "Hook", 9: "Runtime", 10: "Prompt",
               11: "Advisory", 12: "Runtime", 13: "Advisory", 14: "Advisory", 15: "Runtime", 16: "Runtime", 17: "Advisory", 21: "Runtime",
               22: "OS-level", 23: "Hook", 24: "Advisory", 25: "Runtime", 26: "Runtime", 27: "Runtime", 28: "Runtime", 29: "Advisory",
               30: "Runtime", 31: "Advisory", 32: "Advisory", 33: "Runtime", 34: "Runtime", 35: "Advisory", 36: "Runtime", 37: "Advisory",
               38: "Advisory", 39: "Advisory", 40: "Runtime", 41: "Hook", 42: "OS-level", 43: "Runtime", 44: "Runtime", 45: "Runtime",
               46: "Runtime", 47: "Advisory", 48: "Advisory", 49: "Runtime", 50: "Advisory", 51: "Runtime"}
ENF_OVERRIDE = {"5.1": "Hook", "8.10": "Hook", "8.11": "Hook", "23.11": "Hook", "42.3": "Runtime", "42.4": "Runtime", "42.5": "Runtime",
                "42.6": "Advisory", "41.4": "Runtime", "41.5": "Runtime", "41.6": "Runtime", "41.7": "Runtime", "41.8": "Advisory", "45.1": "Runtime"}
PORT = {22: "Linux (ns/bwrap/docker); rlimit elsewhere", 42: "Linux-only (ns)", 27: "Adapter", 28: "Adapter", 36: "Adapter"}
PORT_OVERRIDE = {"42.7": "macOS (untested)", "42.3": "Native", "42.4": "Native", "42.5": "Native", "42.6": "Native", "47.5": "Adapter",
                 "46.5": "Windows (untested)", "45.1": "Adapter (gh)", "46.2": "Adapter (GitHub)"}


def dimensions(r: dict, st: dict) -> dict:
    sec = int(r["id"].split(".")[0])
    v = r["verified"]
    if v.startswith("Planned"):
        return {"impl": "Missing", "testing": "None", "enforcement": "—", "portability": "—", "evidence": "None", "maturity": "Planned"}
    doc, conf = v.startswith("Doc"), v.startswith("Configure")
    tested = v.startswith("Tested")
    names = [e[5:] for e in r["evidence"] if e.startswith("self:") and st.get(e[5:]) == "pass"]
    bench = [e for e in r["evidence"] if e.startswith(("bench:", "corpus:"))]
    if not tested:
        testing = "None"
    elif bench and not names:
        testing = "Benchmarked"
    elif any(n.startswith(ADVERSARIAL_PREFIXES) for n in names) or (bench and names):
        testing = "Adversarial" if not bench else "Adversarial + Benchmarked"
    elif names and all(n in UNIT_TESTS for n in names):
        testing = "Unit"
    else:
        testing = "Integration"
    enf = "Prompt" if doc else ENF_OVERRIDE.get(r["id"], ENFORCEMENT.get(sec, "Runtime"))
    port = PORT_OVERRIDE.get(r["id"], PORT.get(sec, "Native"))
    impl = "Implemented (doc)" if doc else "Partial" if conf or "configure" in v else "Implemented"
    ci = (read_json(STATE / "ci-evidence.json", {}) or {})
    on_ci = tested and ci.get("ok") and any((ci.get("results") or {}).get(n) == "pass" for n in names)
    evidence = "CI" if on_ci else "Local" if tested else "None"
    if doc:
        mat = "—"
    elif evidence == "CI" and ("Adversarial" in testing or "Benchmarked" in testing) and enf in {"Hook", "Runtime", "OS-level"} \
            and "untested" not in port:
        mat = "Production-ready"                 # only with CI evidence: a local pass is not enough
    elif tested:
        mat = "Stable"
    else:
        mat = "Experimental"
    return {"impl": impl, "testing": testing, "enforcement": enf, "portability": port, "evidence": evidence, "maturity": mat}


# the whole suite on the oldest supported interpreter (recorded by `aidlc self-test` → state/selftest-pythons.json)
COVERAGE["46.4"] = ["python:3.9"]
ROW = re.compile(r"^\| (\d+\.\d+) \| (.+?) \| (.+?) \| (.+?) \|(?: .*\|)?$")


def run_selftests() -> int:
    """Run the self-tests and record per-test results."""
    if not (AIDLC / "tests").is_dir():
        say("The kit's self-tests are not installed here (the solo install profile leaves them out).\n"
            "Reinstall with `install.sh --profile team` to get them; the gates work the same either way.")
        return 2
    sys.path.insert(0, str(AIDLC / "tests"))
    from core import AGENT_ENV_MARKERS
    for k in AGENT_ENV_MARKERS:          # the suite models a plain human shell; tests that play an agent set these
        os.environ.pop(k, None)
    suite = unittest.defaultTestLoader.discover(str(AIDLC / "tests"))
    res = {}

    class R(unittest.TextTestResult):
        def addSuccess(self, test):
            super().addSuccess(test)
            res[test._testMethodName] = "pass"

        def addFailure(self, test, err):
            super().addFailure(test, err)
            res[test._testMethodName] = "fail"

        def addError(self, test, err):
            super().addError(test, err)
            res[getattr(test, "_testMethodName", str(test))] = "fail"

        def addSkip(self, test, reason):
            super().addSkip(test, reason)
            res[test._testMethodName] = "skip"
    r = unittest.TextTestRunner(verbosity=2, resultclass=R).run(suite)
    write_json(STATE / "selftest.json", {"ts": now(), "results": res, "passed": sum(v == "pass" for v in res.values()), "total": len(res),
                                         "python": sys.version.split()[0]})
    hist = read_json(STATE / "selftest-pythons.json", {}) or {}
    hist[".".join(sys.version.split()[0].split(".")[:2])] = {"ts": now(), "ok": not (r.failures or r.errors),
                                                             "passed": sum(v == "pass" for v in res.values()), "total": len(res)}
    write_json(STATE / "selftest-pythons.json", hist)
    if os.environ.get("GITHUB_ACTIONS") == "true" or os.environ.get("CI") == "true":
        write_json(STATE / "ci-evidence.json", {"ts": now(), "ok": not (r.failures or r.errors), "results": res,
                                                "runner": os.environ.get("RUNNER_OS", ""), "python": sys.version.split()[0]})
    return 0 if r.wasSuccessful() else 1


def verify() -> list[dict]:
    """Classify every tracker row."""
    # installed copies keep the kit's tracker in .aidlc/kit/; a project's own FEATURES.md at the root is never read
    tracker = next((p for p in (AIDLC / "kit" / "FEATURES.md", ROOT / "FEATURES.md") if p.exists() and
                    (p.parent.name == "kit" or (ROOT / "install.sh").exists())), AIDLC / "kit" / "FEATURES.md")
    if not tracker.exists():
        raise SystemExit("❌ FEATURES.md not found")
    st = (read_json(STATE / "selftest.json", {}) or {}).get("results", {})
    bench = {r["scenario"]: ("pass" if r["ok"] else "fail") for r in (read_json(STATE / "bench.json", {}) or {}).get("results", [])}
    pys = read_json(STATE / "selftest-pythons.json", {}) or {}
    corp = read_json(STATE / "corpus.json", {}) or {}
    corpus_ok = ("pass" if corp.get("repos") and not corp.get("crashed") and (corp.get("mean_onboarding_score") or 0) >= 0.9 else "fail") if corp else None
    rows = []
    for line in tracker.read_text().splitlines():
        m = ROW.match(line.strip())
        if not m:
            continue
        fid, feat, status, where = m.groups()
        ev = COVERAGE.get(fid, [])
        results = [st.get(e[5:]) if e.startswith("self:") else corpus_ok if e.startswith("corpus:")
                   else (("pass" if (pys.get(e[7:]) or {}).get("ok") else "fail") if e[7:] in pys else None) if e.startswith("python:")
                   else bench.get(e[6:]) for e in ev]
        base = status.split("(")[0].strip()
        if base.startswith("Planned"):
            v = "Planned"                                    # next steps: not built, never counted as built or tested
        elif base.startswith("Doc") and not base.startswith("Doc +"):
            v = "Doc"
        elif "fail" in results:
            v = "Failing"
        elif ev and all(r == "pass" for r in results if r is not None) and any(r == "pass" for r in results):
            v = "Tested" + (" + configure" if "onfigure" in base else "")
        elif base.startswith("Configure"):
            v = "Configure"
        else:
            v = "Built (untested)" + (" + configure" if "onfigure" in base else "")
        rows.append({"id": fid, "feature": feat, "declared": status, "verified": v, "evidence": ev, "where": where})
    return rows


def cli(do_verify: bool, update: bool) -> int:
    rows = verify()
    from collections import Counter
    c = Counter(r["verified"].split(" +")[0] for r in rows)
    md = [f"# Feature verification ({now()})", "", "Tested = covered by a self-test or bench scenario that passed in the last run.", "",
          f"**{c.get('Tested', 0)} tested · {c.get('Built (untested)', 0)} built but untested · {c.get('Failing', 0)} failing · "
          f"{c.get('Doc', 0)} documentation · {c.get('Configure', 0)} need configuration** (of {len(rows)})", "",
          "| # | Feature | Verified status | Evidence |", "|---|---|---|---|"]
    md += [f"| {r['id']} | {r['feature'][:90]} | {r['verified']} | {', '.join(r['evidence']) or '-'} |" for r in rows]
    (STATE / "feature-verification.md").write_text("\n".join(md) + "\n")
    say(f"Features: {len(rows)} · " + " · ".join(f"{k} {v}" for k, v in c.most_common()) + " → .aidlc/state/feature-verification.md")
    if update:
        st = (read_json(STATE / "selftest.json", {}) or {}).get("results", {})
        tracker = next((p for p in (AIDLC / "kit" / "FEATURES.md", ROOT / "FEATURES.md") if p.exists() and
                        (p.parent.name == "kit" or (ROOT / "install.sh").exists())), AIDLC / "kit" / "FEATURES.md")
        lines = tracker.read_text().splitlines()
        by = {r["id"]: r for r in rows}
        out = []
        for line in lines:
            s = line.strip()
            if s.startswith("| # | Feature | Status | Where |"):
                line = "| # | Feature | Status | Where | Impl | Testing | Enforcement | Portability | Evidence | Maturity |"
            elif s.startswith("|---|---|---|---|"):
                line = "|---|---|---|---|---|---|---|---|---|---|"
            else:
                m = ROW.match(s)
                if m and m.group(1) in by:
                    r = by[m.group(1)]
                    dm = dimensions(r, st)
                    line = (f"| {r['id']} | {r['feature']} | {r['verified']} | {r['where']} | {dm['impl']} | {dm['testing']} | "
                            f"{dm['enforcement']} | {dm['portability']} | {dm['evidence']} | {dm['maturity']} |")
            out.append(line)
        tracker.write_text("\n".join(out) + "\n")
        from collections import Counter as _C3
        mats = _C3(dimensions(r, st)["maturity"] for r in rows)
        say("✅ FEATURES.md status + dimension columns updated from evidence · maturity: " + ", ".join(f"{k} {v}" for k, v in mats.most_common()))
    return 1 if c.get("Failing") else 0

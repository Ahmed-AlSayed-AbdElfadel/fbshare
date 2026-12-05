# Requests table (157) - fbshare 4.0.0

Laptop-proven: 0 of 157. Nothing has run on the real laptop or real Facebook yet.
Totals: 93 simulator-only, 25 code only, 39 open.
Simulator-only means a local test proves the logic, not the real screen. Real-UI requests stay unproven until the dry windows produce logs, shots and Gemini JSON.
Numbers are read from test names and from `req N` comments, so a row is a claim about a named test, not a judgement.

| # | Status | Evidence (test or file) |
|---|---|---|
| 1 | Open |  |
| 2 | Simulator-only (test) | test_new_pieces.py::test_model_ids_are_the_3_4_2_ones |
| 3 | Simulator-only (test) | test_new_pieces.py::test_model_ids_are_the_3_4_2_ones |
| 4 | Simulator-only (test) | test_new_pieces.py::test_model_ids_are_the_3_4_2_ones |
| 5 | Open |  |
| 6 | Open |  |
| 7 | Simulator-only (test) | test_adapters.py::test_dry_full_run_no_post_7_20, test_machine_status.py::test_dry_never_posts_7_20 |
| 8 | Open |  |
| 9 | Simulator-only (test) | test_machine_status.py::test_status_scrubs_9_17 |
| 10 | Open |  |
| 11 | Open |  |
| 12 | Simulator-only (test) | test_machine_status.py::test_backup_12 |
| 13 | Open |  |
| 14 | Open |  |
| 15 | Open |  |
| 16 | Open |  |
| 17 | Simulator-only (test) | test_adapters.py::test_key_not_in_error_17, test_guards.py::test_scrub_17, test_machine_status.py::test_status_scrubs_9_17 |
| 18 | Open |  |
| 19 | Open |  |
| 20 | Simulator-only (test) | test_adapters.py::test_dry_full_run_no_post_7_20, test_adapters.py::test_live_without_order_refused_20, test_adapters.py::test_remote_live_start_refused_20 |
| 21 | Simulator-only (test) | test_adapters.py::test_no_setting_enables_live_21 |
| 22 | Open |  |
| 23 | Simulator-only (test) | test_machine_status.py::test_verification_aborts_23_24_143, test_new_pieces.py::test_stop_on_session_abort_23_24 |
| 24 | Simulator-only (test) | test_machine_status.py::test_verification_aborts_23_24_143, test_new_pieces.py::test_stop_on_session_abort_23_24 |
| 25 | Code only, no test | appsettings.py |
| 26 | Open |  |
| 27 | Open |  |
| 28 | Simulator-only (test) | test_new_pieces.py::test_inactive_without_chat_28 |
| 29 | Simulator-only (test) | test_new_pieces.py::test_arabic_goes_to_clipboard_29_36, test_new_pieces.py::test_login_waits_for_the_owner_and_checks_page_29_38 |
| 30 | Simulator-only (test) | test_machine_status.py::test_prune_keeps_30_132 |
| 31 | Open |  |
| 32 | Code only, no test | chrome.py |
| 33 | Code only, no test | machine.py |
| 34 | Open |  |
| 35 | Open |  |
| 36 | Simulator-only (test) | test_new_pieces.py::test_arabic_goes_to_clipboard_29_36 |
| 37 | Open |  |
| 38 | Simulator-only (test) | test_new_pieces.py::test_login_waits_for_the_owner_and_checks_page_29_38 |
| 39 | Code only, no test | store.py |
| 40 | Simulator-only (test) | test_store.py::test_no_mixing_40, test_vision_image.py::test_timeout_40_154 |
| 41 | Open |  |
| 42 | Simulator-only (test) | test_store.py::test_import_checks_42 |
| 43 | Simulator-only (test) | test_store.py::test_same_name_separate_43 |
| 44 | Simulator-only (test) | test_store.py::test_clean_44_and_log |
| 45 | Simulator-only (test) | test_store.py::test_count_mismatch_45 |
| 46 | Simulator-only (test) | test_store.py::test_join_pending_46 |
| 47 | Code only, no test | store.py |
| 48 | Simulator-only (test) | test_store.py::test_exports_48_49 |
| 49 | Simulator-only (test) | test_store.py::test_exports_48_49 |
| 50 | Open |  |
| 51 | Code only, no test | store.py |
| 52 | Simulator-only (test) | test_store.py::test_rotation_52 |
| 53 | Simulator-only (test) | test_store.py::test_once_per_day_53_and_uncertain_96 |
| 54 | Open |  |
| 55 | Simulator-only (test) | test_store.py::test_reimport_keeps_history_55 |
| 56 | Code only, no test | store.py |
| 57 | Simulator-only (test) | test_planner_behavior.py::test_plan_rules_57_62_64_68 |
| 58 | Simulator-only (test) | test_planner_behavior.py::test_ramp_58_61 |
| 59 | Open |  |
| 60 | Open |  |
| 61 | Simulator-only (test) | test_planner_behavior.py::test_ramp_58_61 |
| 62 | Simulator-only (test) | test_planner_behavior.py::test_plan_rules_57_62_64_68 |
| 63 | Code only, no test | appsettings.py |
| 64 | Simulator-only (test) | test_planner_behavior.py::test_plan_rules_57_62_64_68 |
| 65 | Simulator-only (test) | test_planner_behavior.py::test_plans_differ_65 |
| 66 | Simulator-only (test) | test_planner_behavior.py::test_day1_66 |
| 67 | Simulator-only (test) | test_planner_behavior.py::test_sleep_67 |
| 68 | Simulator-only (test) | test_planner_behavior.py::test_each_group_only_own_page_68, test_planner_behavior.py::test_plan_rules_57_62_64_68 |
| 69 | Simulator-only (test) | test_planner_behavior.py::test_counter_diff_69_71 |
| 70 | Simulator-only (test) | test_planner_behavior.py::test_overcap_detected_70 |
| 71 | Simulator-only (test) | test_planner_behavior.py::test_counter_diff_69_71 |
| 72 | Open |  |
| 73 | Code only, no test | planner.py |
| 74 | Code only, no test | appsettings.py, planner.py |
| 75 | Code only, no test | behavior.py |
| 76 | Simulator-only (test) | test_planner_behavior.py::test_profile_clipped_and_distinct_76_78 |
| 77 | Simulator-only (test) | test_planner_behavior.py::test_jitter_77 |
| 78 | Simulator-only (test) | test_planner_behavior.py::test_profile_clipped_and_distinct_76_78 |
| 79 | Simulator-only (test) | test_planner_behavior.py::test_pace_79 |
| 80 | Open |  |
| 81 | Open |  |
| 82 | Simulator-only (test) | test_planner_behavior.py::test_mouse_curved_82 |
| 83 | Open |  |
| 84 | Simulator-only (test) | test_planner_behavior.py::test_step_order_guarded_84 |
| 85 | Simulator-only (test) | test_planner_behavior.py::test_gaps_never_repeat_85 |
| 86 | Code only, no test | behavior.py |
| 87 | Simulator-only (test) | test_planner_behavior.py::test_seed_unique_87 |
| 88 | Simulator-only (test) | test_planner_behavior.py::test_compare_10_windows_88_89 |
| 89 | Simulator-only (test) | test_planner_behavior.py::test_compare_10_windows_88_89 |
| 90 | Simulator-only (test) | test_planner_behavior.py::test_disclaimer_90 |
| 91 | Code only, no test | machine.py |
| 92 | Open |  |
| 93 | Simulator-only (test) | test_machine_status.py::test_name_mismatch_stops_93 |
| 94 | Simulator-only (test) | test_machine_status.py::test_live_posts_and_verifies_94 |
| 95 | Simulator-only (test) | test_machine_status.py::test_one_attempt_per_group_95 |
| 96 | Simulator-only (test) | test_machine_status.py::test_live_unclear_is_uncertain_96, test_store.py::test_once_per_day_53_and_uncertain_96 |
| 97 | Open |  |
| 98 | Open |  |
| 99 | Open |  |
| 100 | Simulator-only (test) | test_machine_status.py::test_popup_closed_without_action_100 |
| 101 | Code only, no test | machine.py |
| 102 | Simulator-only (test) | test_machine_status.py::test_failure_resets_streak_102 |
| 103 | Simulator-only (test) | test_machine_status.py::test_session_three_failures_stop_103_105 |
| 104 | Open |  |
| 105 | Simulator-only (test) | test_machine_status.py::test_session_three_failures_stop_103_105 |
| 106 | Code only, no test | anchors.py, calibrate.py, capture.py |
| 107 | Code only, no test | gemini.py, vision.py |
| 108 | Open |  |
| 109 | Simulator-only (test) | test_vision_image.py::test_mismatch_stops_109 |
| 110 | Code only, no test | appsettings.py |
| 111 | Simulator-only (test) | test_vision_image.py::test_model_switch_80pct_111 |
| 112 | Simulator-only (test) | test_adapters.py::test_request_has_two_images_and_target_112, test_vision_image.py::test_three_inputs_required_112 |
| 113 | Simulator-only (test) | test_adapters.py::test_bad_reply_refused_113, test_vision_image.py::test_bad_replies_113 |
| 114 | Simulator-only (test) | test_machine_status.py::test_low_conf_stops_group_not_post_114 |
| 115 | Simulator-only (test) | test_vision_image.py::test_stale_snapshot_115 |
| 116 | Open |  |
| 117 | Code only, no test | machine.py, vision.py |
| 118 | Simulator-only (test) | test_vision_image.py::test_ok_returns_and_logs_118_154 |
| 119 | Simulator-only (test) | test_vision_image.py::test_crop_119 |
| 120 | Simulator-only (test) | test_vision_image.py::test_no_infinite_retry_120, test_vision_image.py::test_session_limit_120 |
| 121 | Simulator-only (test) | test_new_pieces.py::test_twenty_cases_all_pass_121, test_vision_image.py::test_20_screen_test_121 |
| 122 | Code only, no test | gemini.py, vision.py |
| 123 | Simulator-only (test) | test_vision_image.py::test_monitor_sampling_and_caps_123_125_126_127 |
| 124 | Simulator-only (test) | test_new_pieces.py::test_ten_windows_table_124, test_vision_image.py::test_monitor_jpeg_124 |
| 125 | Simulator-only (test) | test_vision_image.py::test_monitor_sampling_and_caps_123_125_126_127 |
| 126 | Simulator-only (test) | test_vision_image.py::test_monitor_sampling_and_caps_123_125_126_127 |
| 127 | Simulator-only (test) | test_vision_image.py::test_monitor_sampling_and_caps_123_125_126_127 |
| 128 | Code only, no test | appsettings.py |
| 129 | Simulator-only (test) | test_machine_status.py::test_append_only_129 |
| 130 | Simulator-only (test) | test_machine_status.py::test_daily_summary_130_131, test_new_pieces.py::test_session_line_130 |
| 131 | Simulator-only (test) | test_machine_status.py::test_daily_summary_130_131 |
| 132 | Simulator-only (test) | test_machine_status.py::test_prune_keeps_30_132 |
| 133 | Simulator-only (test) | test_machine_status.py::test_weekly_133 |
| 134 | Open |  |
| 135 | Simulator-only (test) | test_machine_status.py::test_abort_alerts_135 |
| 136 | Open |  |
| 137 | Code only, no test | machine.py, store.py |
| 138 | Simulator-only (test) | test_store.py::test_reject_rules_138_140 |
| 139 | Code only, no test | store.py |
| 140 | Simulator-only (test) | test_store.py::test_reject_rules_138_140 |
| 141 | Code only, no test | store.py |
| 142 | Simulator-only (test) | test_store.py::test_mass_reject_142 |
| 143 | Simulator-only (test) | test_machine_status.py::test_verification_aborts_23_24_143 |
| 144 | Code only, no test | store.py |
| 145 | Code only, no test | machine.py, store.py, winmouse.py |
| 146 | Simulator-only (test) | test_machine_status.py::test_retry_max_two_with_growing_gaps_146 |
| 147 | Simulator-only (test) | test_machine_status.py::test_network_abort_after_retries_147, test_machine_status.py::test_resume_from_checkpoint_147_148 |
| 148 | Simulator-only (test) | test_adapters.py::test_changed_screen_no_click_148, test_adapters.py::test_record_verify_and_mismatch_148, test_machine_status.py::test_resume_from_checkpoint_147_148 |
| 149 | Open |  |
| 150 | Open |  |
| 151 | Simulator-only (test) | test_adapters.py::test_live_low_conf_no_click_151, test_guards.py::test_conf_gate_151, test_guards.py::test_post_click_151_20 |
| 152 | Simulator-only (test) | test_adapters.py::test_chip_mismatch_stops_group_152, test_adapters.py::test_uncalibrated_chip_refused_152, test_guards.py::test_chip_guard_152 |
| 153 | Simulator-only (test) | test_adapters.py::test_flag_fails_audit_153, test_adapters.py::test_no_install_function_153, test_adapters.py::test_single_use_153 |
| 154 | Simulator-only (test) | test_guards.py::test_timeout_154, test_vision_image.py::test_ok_returns_and_logs_118_154, test_vision_image.py::test_repeated_slow_stops_session_154 |
| 155 | Simulator-only (test) | test_guards.py::test_stability_155_157, test_vision_image.py::test_video_only_change_is_stable_155_156 |
| 156 | Simulator-only (test) | test_vision_image.py::test_video_only_change_is_stable_155_156 |
| 157 | Simulator-only (test) | test_guards.py::test_stability_155_157, test_vision_image.py::test_flow_157 |

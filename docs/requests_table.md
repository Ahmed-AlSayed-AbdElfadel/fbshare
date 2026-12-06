# Requests table (157) - fbshare 4.0.0

Copy: review copy 19. Commit: (filled by whoever pushes this copy)

Logic Done = a simulator test in this tree proves the logic. Laptop Done = a real dry window on the laptop proved it.
Logic Done: 119 of 157. Laptop Done: 0 of 157. Neither number is a claim about the real screen.

| # | Logic Done (simulator) | Laptop Done (real UI) | Code that mentions it |
|---|---|---|---|
| 1 | no simulator test | no | - |
| 2 | test_copy9.py::test_the_default_source_is_the_3_4_2_program_folder, test_new_pieces.py::test_model_ids_are_the_3_4_2_ones | no | - |
| 3 | test_copy9.py::test_the_default_source_is_the_3_4_2_program_folder, test_new_pieces.py::test_model_ids_are_the_3_4_2_ones | no | capture.py |
| 4 | test_copy9.py::test_the_default_source_is_the_3_4_2_program_folder, test_new_pieces.py::test_model_ids_are_the_3_4_2_ones | no | appsettings.py |
| 5 | no simulator test | no | - |
| 6 | no simulator test | no | - |
| 7 | test_adapters.py::test_dry_full_run_no_post_7_20, test_machine_status.py::test_dry_never_posts_7_20 | no | __init__.py, appsettings.py, machine.py, main.py |
| 8 | no simulator test | no | - |
| 9 | test_machine_status.py::test_status_scrubs_9_17 | no | driver.py, status.py |
| 10 | no simulator test | no | - |
| 11 | no simulator test | no | - |
| 12 | test_machine_status.py::test_backup_12 | no | status.py |
| 13 | no simulator test | no | - |
| 14 | no simulator test | no | - |
| 15 | no simulator test | no | - |
| 16 | no simulator test | no | - |
| 17 | test_adapters.py::test_key_not_in_error_17, test_guards.py::test_scrub_17, test_machine_status.py::test_status_scrubs_9_17, test_new_pieces.py::test_scrubs_key_17 | no | monitor.py |
| 18 | no simulator test | no | - |
| 19 | test_copy19.py::test_the_marker_is_review_19 | no | - |
| 20 | test_adapters.py::test_dry_full_run_no_post_7_20, test_adapters.py::test_live_without_order_refused_20, test_adapters.py::test_remote_live_start_refused_20, test_adapters.py::test_tampered_refused_20, test_adapters.py::test_valid_order_20_153, test_guards.py::test_orders_20, test_guards.py::test_post_click_151_20, test_machine_status.py::test_dry_never_posts_7_20, test_vision_image.py::test_20_screen_test_121 | no | __init__.py, guards.py, machine.py, main.py, orderfile.py |
| 21 | test_adapters.py::test_no_setting_enables_live_21 | no | __init__.py, machine.py, main.py, orderfile.py |
| 22 | no simulator test | no | - |
| 23 | test_machine_status.py::test_verification_aborts_23_24_143, test_new_pieces.py::test_stop_on_session_abort_23_24 | no | machine.py |
| 24 | test_machine_status.py::test_verification_aborts_23_24_143, test_new_pieces.py::test_stop_on_session_abort_23_24 | no | machine.py |
| 25 | test_requests_extra.py::test_req25_local_file_can_only_tighten | no | appsettings.py |
| 26 | no simulator test | no | - |
| 27 | no simulator test | no | - |
| 28 | test_new_pieces.py::test_inactive_without_chat_28 | no | - |
| 29 | test_new_pieces.py::test_arabic_goes_to_clipboard_29_36, test_new_pieces.py::test_login_waits_for_the_owner_and_checks_page_29_38 | no | appsettings.py |
| 30 | test_machine_status.py::test_prune_keeps_30_132 | no | - |
| 31 | no simulator test | no | - |
| 32 | test_copy17.py::test_a_handle_above_32_bits_round_trips, test_copy17.py::test_the_handle_the_test_uses_would_be_truncated_by_a_32_bit_declaration, test_requests_extra.py::test_req32_dedicated_profile_and_launch_args | no | chrome.py |
| 33 | test_requests_extra.py::test_req33_session_expired_aborts_the_run | no | machine.py |
| 34 | no simulator test | no | - |
| 35 | no simulator test | no | - |
| 36 | test_new_pieces.py::test_arabic_goes_to_clipboard_29_36 | no | appsettings.py, chrome.py |
| 37 | no simulator test | no | - |
| 38 | test_new_pieces.py::test_login_waits_for_the_owner_and_checks_page_29_38 | no | - |
| 39 | test_requests_extra.py::test_req39_all_or_nothing_and_one_page | no | store.py |
| 40 | test_store.py::test_no_mixing_40, test_vision_image.py::test_timeout_40_154 | no | store.py |
| 41 | no simulator test | no | - |
| 42 | test_store.py::test_import_checks_42 | no | store.py |
| 43 | test_store.py::test_same_name_separate_43 | no | store.py |
| 44 | test_store.py::test_clean_44_and_log | no | store.py |
| 45 | test_store.py::test_count_mismatch_45 | no | store.py |
| 46 | test_store.py::test_join_pending_46 | no | store.py |
| 47 | test_requests_extra.py::test_req47_targetable_rules | no | store.py |
| 48 | test_store.py::test_exports_48_49 | no | store.py |
| 49 | test_store.py::test_exports_48_49 | no | store.py |
| 50 | no simulator test | no | - |
| 51 | test_requests_extra.py::test_req51_duplicate_id_rejected_same_name_kept | no | store.py |
| 52 | test_store.py::test_rotation_52 | no | - |
| 53 | test_store.py::test_once_per_day_53_and_uncertain_96 | no | store.py |
| 54 | no simulator test | no | - |
| 55 | test_store.py::test_reimport_keeps_history_55 | no | store.py |
| 56 | test_requests_extra.py::test_req56_exports_accepted_and_rejected | no | store.py |
| 57 | test_planner_behavior.py::test_plan_rules_57_62_64_68 | no | appsettings.py, planner.py |
| 58 | test_planner_behavior.py::test_ramp_58_61 | no | appsettings.py |
| 59 | no simulator test | no | - |
| 60 | no simulator test | no | - |
| 61 | test_planner_behavior.py::test_ramp_58_61 | no | appsettings.py, planner.py |
| 62 | test_planner_behavior.py::test_plan_rules_57_62_64_68 | no | appsettings.py |
| 63 | test_requests_extra.py::test_req63_break_range_narrows_only | no | appsettings.py |
| 64 | test_planner_behavior.py::test_plan_rules_57_62_64_68 | no | appsettings.py |
| 65 | test_planner_behavior.py::test_plans_differ_65 | no | - |
| 66 | test_planner_behavior.py::test_day1_66 | no | appsettings.py, planner.py |
| 67 | test_planner_behavior.py::test_sleep_67 | no | appsettings.py |
| 68 | test_planner_behavior.py::test_each_group_only_own_page_68, test_planner_behavior.py::test_plan_rules_57_62_64_68 | no | - |
| 69 | test_planner_behavior.py::test_counter_diff_69_71 | no | - |
| 70 | test_planner_behavior.py::test_overcap_detected_70 | no | - |
| 71 | test_planner_behavior.py::test_counter_diff_69_71 | no | - |
| 72 | no simulator test | no | - |
| 73 | test_requests_extra.py::test_req73_dry_plan_is_the_same_plan | no | planner.py |
| 74 | test_requests_extra.py::test_req74_numbers_come_from_settings | no | appsettings.py, planner.py |
| 75 | test_requests_extra.py::test_req75_profile_inside_safe_ranges | no | behavior.py |
| 76 | test_planner_behavior.py::test_profile_clipped_and_distinct_76_78 | no | - |
| 77 | test_planner_behavior.py::test_jitter_77 | no | appsettings.py, behavior.py |
| 78 | test_planner_behavior.py::test_profile_clipped_and_distinct_76_78 | no | behavior.py |
| 79 | test_planner_behavior.py::test_pace_79 | no | appsettings.py, behavior.py |
| 80 | no simulator test | no | - |
| 81 | no simulator test | no | - |
| 82 | test_planner_behavior.py::test_mouse_curved_82 | no | - |
| 83 | no simulator test | no | - |
| 84 | test_planner_behavior.py::test_step_order_guarded_84 | no | - |
| 85 | test_planner_behavior.py::test_gaps_never_repeat_85 | no | - |
| 86 | test_requests_extra.py::test_req86_end_style_varies_and_note_is_honest | no | behavior.py |
| 87 | test_planner_behavior.py::test_seed_unique_87 | no | - |
| 88 | test_planner_behavior.py::test_compare_10_windows_88_89 | no | - |
| 89 | test_planner_behavior.py::test_compare_10_windows_88_89 | no | behavior.py |
| 90 | test_planner_behavior.py::test_disclaimer_90 | no | behavior.py, winmouse.py |
| 91 | test_copy12.py::test_a_group_url_is_refused_91, test_copy12.py::test_for_page_names_the_page_it_is_missing_for_91, test_copy12.py::test_no_navigation_in_a_session_is_a_group_url_91, test_copy12.py::test_the_browser_itself_refuses_a_group_url_91, test_copy12.py::test_the_first_navigation_of_a_session_is_the_post_url_91, test_copy12.py::test_the_kind_read_runs_on_the_post_of_that_page_91, test_new_pieces.py::test_open_url_refuses_a_group_page_91, test_requests_extra.py::test_req91_a_page_without_a_post_url_refuses_before_navigating, test_requests_extra.py::test_req91_open_page_navigates_to_the_post_url | no | browser.py, machine.py, main.py, posturl.py |
| 92 | no simulator test | no | - |
| 93 | test_copy11.py::test_the_machine_still_stops_on_a_false_match_93, test_machine_status.py::test_name_mismatch_stops_93 | no | machine.py |
| 94 | test_machine_status.py::test_live_posts_and_verifies_94 | no | - |
| 95 | test_machine_status.py::test_one_attempt_per_group_95 | no | - |
| 96 | test_machine_status.py::test_live_unclear_is_uncertain_96, test_store.py::test_once_per_day_53_and_uncertain_96 | no | machine.py, store.py |
| 97 | no simulator test | no | - |
| 98 | no simulator test | no | - |
| 99 | no simulator test | no | - |
| 100 | test_machine_status.py::test_popup_closed_without_action_100 | no | driver.py, machine.py |
| 101 | test_requests_extra.py::test_req101_missing_chrome_window_refuses | no | browser.py, machine.py |
| 102 | test_machine_status.py::test_failure_resets_streak_102 | no | driver.py, machine.py |
| 103 | test_machine_status.py::test_session_three_failures_stop_103_105 | no | appsettings.py, machine.py |
| 104 | no simulator test | no | - |
| 105 | test_machine_status.py::test_session_three_failures_stop_103_105 | no | - |
| 106 | test_requests_extra.py::test_req106_click_lands_inside_the_calibrated_box | no | anchors.py, calibrate.py, capture.py, machine.py, winmouse.py |
| 107 | test_requests_extra.py::test_req107_vision_needs_snapshot_anchor_and_target | no | gemini.py, vision.py |
| 108 | no simulator test | no | - |
| 109 | test_vision_image.py::test_mismatch_stops_109 | no | vision.py |
| 110 | test_requests_extra.py::test_req110_switches_to_fallback_after_errors | no | appsettings.py |
| 111 | test_vision_image.py::test_model_switch_80pct_111 | no | appsettings.py, vision.py |
| 112 | test_adapters.py::test_request_has_two_images_and_target_112, test_vision_image.py::test_three_inputs_required_112 | no | anchors.py, calibrate.py, vision.py |
| 113 | test_adapters.py::test_bad_reply_refused_113, test_vision_image.py::test_bad_replies_113 | no | - |
| 114 | test_machine_status.py::test_low_conf_stops_group_not_post_114 | no | appsettings.py, machine.py |
| 115 | test_vision_image.py::test_stale_snapshot_115 | no | vision.py |
| 116 | no simulator test | no | - |
| 117 | test_requests_extra.py::test_req117_match_false_is_a_mismatch | no | machine.py, vision.py |
| 118 | test_vision_image.py::test_ok_returns_and_logs_118_154 | no | vision.py |
| 119 | test_vision_image.py::test_crop_119 | no | winmouse.py |
| 120 | test_vision_image.py::test_no_infinite_retry_120, test_vision_image.py::test_session_limit_120 | no | appsettings.py, machine.py, vision.py |
| 121 | test_new_pieces.py::test_twenty_cases_all_pass_121, test_vision_image.py::test_20_screen_test_121 | no | main.py, screencases.py, screens.py |
| 122 | test_requests_extra.py::test_req122_session_vision_limit_stops | no | gemini.py, vision.py |
| 123 | test_vision_image.py::test_monitor_sampling_and_caps_123_125_126_127 | no | appsettings.py, monitor.py |
| 124 | test_new_pieces.py::test_ten_windows_table_124, test_vision_image.py::test_monitor_jpeg_124 | no | - |
| 125 | test_vision_image.py::test_monitor_sampling_and_caps_123_125_126_127 | no | imagelogic.py |
| 126 | test_vision_image.py::test_monitor_sampling_and_caps_123_125_126_127 | no | imagelogic.py |
| 127 | test_vision_image.py::test_monitor_sampling_and_caps_123_125_126_127 | no | appsettings.py |
| 128 | test_requests_extra.py::test_req128_chat_id_comes_from_settings | no | appsettings.py |
| 129 | test_machine_status.py::test_append_only_129 | no | monitor.py |
| 130 | test_machine_status.py::test_daily_summary_130_131, test_new_pieces.py::test_session_line_130 | no | status.py |
| 131 | test_machine_status.py::test_daily_summary_130_131 | no | - |
| 132 | test_machine_status.py::test_prune_keeps_30_132 | no | - |
| 133 | test_machine_status.py::test_weekly_133 | no | status.py |
| 134 | no simulator test | no | - |
| 135 | test_machine_status.py::test_abort_alerts_135 | no | machine.py, monitor.py |
| 136 | no simulator test | no | - |
| 137 | test_requests_extra.py::test_req137_every_result_is_recorded_with_its_mode | no | machine.py, store.py |
| 138 | test_store.py::test_reject_rules_138_140 | no | appsettings.py, store.py |
| 139 | test_requests_extra.py::test_req139_one_week_then_blocked | no | store.py |
| 140 | test_store.py::test_reject_rules_138_140 | no | store.py |
| 141 | test_requests_extra.py::test_req141_rejected_export_lists_the_right_states | no | store.py |
| 142 | test_store.py::test_mass_reject_142 | no | appsettings.py, store.py |
| 143 | test_machine_status.py::test_verification_aborts_23_24_143 | no | machine.py |
| 144 | test_requests_extra.py::test_req144_mass_reject_threshold | no | store.py |
| 145 | test_requests_extra.py::test_req145_corner_stop_and_categories | no | machine.py, store.py, winmouse.py |
| 146 | test_machine_status.py::test_retry_max_two_with_growing_gaps_146 | no | appsettings.py, machine.py |
| 147 | test_machine_status.py::test_network_abort_after_retries_147, test_machine_status.py::test_resume_from_checkpoint_147_148 | no | driver.py, machine.py |
| 148 | test_adapters.py::test_changed_screen_no_click_148, test_adapters.py::test_record_verify_and_mismatch_148, test_machine_status.py::test_resume_from_checkpoint_147_148 | no | anchors.py, calibrate.py, capture.py, driver.py, imagelogic.py, machine.py |
| 149 | no simulator test | no | - |
| 150 | no simulator test | no | - |
| 151 | test_adapters.py::test_live_low_conf_no_click_151, test_guards.py::test_conf_gate_151, test_guards.py::test_post_click_151_20, test_vision_image.py::test_low_conf_one_retake_then_stop_151 | no | appsettings.py, vision.py |
| 152 | test_adapters.py::test_chip_mismatch_stops_group_152, test_adapters.py::test_row_mismatch_stops_group_before_the_click_152, test_adapters.py::test_uncalibrated_chip_logs_once_and_does_not_refuse_152, test_copy11.py::test_the_chip_case_is_gone_and_the_row_cases_are_there_152, test_copy11.py::test_the_first_duplicate_runs_and_the_later_one_is_logged_and_counted_152, test_copy11.py::test_the_first_planned_group_with_a_name_is_kept_and_the_later_ones_skip_152, test_copy11.py::test_the_machine_does_not_stop_a_group_for_a_chip_that_is_not_there_152, test_guards.py::test_chip_guard_152 | no | driver.py, machine.py, planner.py, screencases.py, screens.py |
| 153 | test_adapters.py::test_flag_fails_audit_153, test_adapters.py::test_no_install_function_153, test_adapters.py::test_single_use_153, test_adapters.py::test_source_never_creates_flag_153, test_adapters.py::test_valid_order_20_153, test_guards.py::test_autostart_153 | no | appsettings.py, main.py, orderfile.py |
| 154 | test_guards.py::test_timeout_154, test_vision_image.py::test_ok_returns_and_logs_118_154, test_vision_image.py::test_repeated_slow_stops_session_154, test_vision_image.py::test_timeout_40_154 | no | appsettings.py, machine.py, vision.py |
| 155 | test_guards.py::test_stability_155_157, test_vision_image.py::test_video_only_change_is_stable_155_156 | no | appsettings.py, capture.py, driver.py, machine.py |
| 156 | test_vision_image.py::test_video_only_change_is_stable_155_156 | no | imagelogic.py |
| 157 | test_guards.py::test_stability_155_157, test_vision_image.py::test_flow_157 | no | appsettings.py, driver.py, machine.py |

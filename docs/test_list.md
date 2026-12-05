# Test list

210 tests, 210 pass, 0 fail.

Run everything with: `python3 tests/run_all.py`. Request numbers come from the test name.

| # | file | test | result | requests | note |
|---|---|---|---|---|---|
| 1 | test_adapters.py | TAnchors::test_box_outside_screen_refused | PASS | - |  |
| 2 | test_adapters.py | TAnchors::test_geometry_changes_refused | PASS | - |  |
| 3 | test_adapters.py | TAnchors::test_old_calibration_rejected | PASS | - |  |
| 4 | test_adapters.py | TAnchors::test_record_verify_and_mismatch_148 | PASS | 148 |  |
| 5 | test_adapters.py | TAudit::test_flag_fails_audit_153 | PASS | 153 |  |
| 6 | test_adapters.py | TAudit::test_secret_in_config_fails | PASS | - |  |
| 7 | test_adapters.py | TAudit::test_tampered_file_fails_signature | PASS | - |  |
| 8 | test_adapters.py | TBridge::test_cli_has_no_install_command | PASS | - |  |
| 9 | test_adapters.py | TBridge::test_no_install_function_153 | PASS | 153 |  |
| 10 | test_adapters.py | TBridge::test_remote_live_start_refused_20 | PASS | 20 |  |
| 11 | test_adapters.py | TCli::test_live_with_bad_order_refused | PASS | - |  |
| 12 | test_adapters.py | TCli::test_live_without_order_refused_20 | PASS | 20 |  |
| 13 | test_adapters.py | TCli::test_no_setting_enables_live_21 | PASS | 21 |  |
| 14 | test_adapters.py | TCli::test_run_has_no_live_default | PASS | - |  |
| 15 | test_adapters.py | TCli::test_source_never_creates_flag_153 | PASS | 153 |  |
| 16 | test_adapters.py | TDriver::test_changed_screen_no_click_148 | PASS | 148 |  |
| 17 | test_adapters.py | TDriver::test_chip_mismatch_stops_group_152 | PASS | 152 |  |
| 18 | test_adapters.py | TDriver::test_dry_full_run_no_post_7_20 | PASS | 7, 20 |  |
| 19 | test_adapters.py | TDriver::test_live_low_conf_no_click_151 | PASS | 151 |  |
| 20 | test_adapters.py | TDriver::test_live_placeholder_caption_refused | PASS | - |  |
| 21 | test_adapters.py | TDriver::test_live_point_outside_box_refused | PASS | - |  |
| 22 | test_adapters.py | TDriver::test_live_with_order_clicks_post_inside_box | PASS | - |  |
| 23 | test_adapters.py | TDriver::test_live_without_order_refused | PASS | - |  |
| 24 | test_adapters.py | TDriver::test_post_step_refused_in_dry | PASS | - |  |
| 25 | test_adapters.py | TDriver::test_uncalibrated_chip_refused_152 | PASS | 152 |  |
| 26 | test_adapters.py | TGemini::test_bad_reply_refused_113 | PASS | 113 |  |
| 27 | test_adapters.py | TGemini::test_good_reply | PASS | - |  |
| 28 | test_adapters.py | TGemini::test_key_not_in_error_17 | PASS | 17 |  |
| 29 | test_adapters.py | TGemini::test_request_has_two_images_and_target_112 | PASS | 112 |  |
| 30 | test_adapters.py | TOrder::test_no_pubkey_refuses | PASS | - |  |
| 31 | test_adapters.py | TOrder::test_single_use_153 | PASS | 153 |  |
| 32 | test_adapters.py | TOrder::test_tampered_refused_20 | PASS | 20 |  |
| 33 | test_adapters.py | TOrder::test_valid_order_20_153 | PASS | 20, 153 |  |
| 34 | test_adapters.py | TOrder::test_wrong_key_expired_dry_kind | PASS | - |  |
| 35 | test_copy6.py | TCalibrationReport::test_calibration_kind_is_recorded_for_reel | PASS | - |  |
| 36 | test_copy6.py | TCalibrationReport::test_calibration_writes_the_report_fields_and_anchor_images | PASS | - |  |
| 37 | test_copy6.py | TPostKind::test_calibration_of_another_kind_is_refused | PASS | - |  |
| 38 | test_copy6.py | TPostKind::test_matching_kind_passes | PASS | - |  |
| 39 | test_copy6.py | TPostKind::test_observed_kind_must_match_the_configured_kind | PASS | - |  |
| 40 | test_copy6.py | TPostKind::test_unknown_observed_kind_is_logged_not_guessed | PASS | - |  |
| 41 | test_copy6.py | TRollback::test_list_backups_and_dry_run | PASS | - |  |
| 42 | test_copy6.py | TRollback::test_rollback_restores_and_snapshots_first | PASS | - |  |
| 43 | test_copy6.py | TUpdateGate::test_good_release_installs_and_backs_up_the_replaced_file | PASS | - |  |
| 44 | test_copy6.py | TUpdateGate::test_tampered_release_is_refused_before_any_overwrite | PASS | - |  |
| 45 | test_copy7.py | TBridgeSpawn::test_bridge_source_has_no_live_flag | PASS | - |  |
| 46 | test_copy7.py | TBridgeSpawn::test_spawn_never_builds_a_live_command_line | PASS | - |  |
| 47 | test_copy7.py | TCaptionShape::test_a_list_caption_is_an_error_not_the_first_variant | PASS | - |  |
| 48 | test_copy7.py | TCaptionShape::test_a_string_caption_is_used | PASS | - |  |
| 49 | test_copy7.py | TCaptionShape::test_post_kind_comment_no_longer_says_it_never_changes_a_click | PASS | - |  |
| 50 | test_copy7.py | TDryRunGate::test_every_page_needs_its_own_successful_dry_run | PASS | - |  |
| 51 | test_copy7.py | TDryRunGate::test_failed_dry_attempt_does_not_open_the_gate | PASS | - |  |
| 52 | test_copy7.py | TKeyImport::test_json_source_is_imported_without_printing_the_key | PASS | - |  |
| 53 | test_copy7.py | TKeyImport::test_json_without_a_key_is_refused | PASS | - |  |
| 54 | test_copy7.py | TKeyImport::test_missing_source_is_refused | PASS | - |  |
| 55 | test_copy7.py | TKeyImport::test_plain_key_file_is_imported | PASS | - |  |
| 56 | test_copy7.py | TNoPersonalData::test_no_real_chat_id_in_the_tree | PASS | - |  |
| 57 | test_guards.py | T::test_autostart_153 | PASS | 153 |  |
| 58 | test_guards.py | T::test_chip_guard_152 | PASS | 152 |  |
| 59 | test_guards.py | T::test_conf_gate_151 | PASS | 151 |  |
| 60 | test_guards.py | T::test_orders_20 | PASS | 20 |  |
| 61 | test_guards.py | T::test_post_click_151_20 | PASS | 151, 20 |  |
| 62 | test_guards.py | T::test_scrub_17 | PASS | 17 |  |
| 63 | test_guards.py | T::test_settings_no_live_flag | PASS | - |  |
| 64 | test_guards.py | T::test_stability_155_157 | PASS | 155, 157 |  |
| 65 | test_guards.py | T::test_timeout_154 | PASS | 154 |  |
| 66 | test_guards_proof.py | TBridgeGuards::test_guard_bridge_at_most_once_across_reboots | PASS | - |  |
| 67 | test_guards_proof.py | TBridgeGuards::test_guard_bridge_domain_is_fbshare_cmd_v1 | PASS | - |  |
| 68 | test_guards_proof.py | TBridgeGuards::test_guard_bridge_expiry | PASS | - |  |
| 69 | test_guards_proof.py | TBridgeGuards::test_guard_command_key_is_not_the_update_key | PASS | - |  |
| 70 | test_guards_proof.py | TBridgeGuards::test_guard_no_remote_live_start | PASS | - |  |
| 71 | test_guards_proof.py | TClipboardGuard::test_guard_clipboard_restored_after_arabic_paste | PASS | - |  |
| 72 | test_guards_proof.py | TConfidenceGuards::test_guard_chip_is_not_the_search_box | PASS | - |  |
| 73 | test_guards_proof.py | TConfidenceGuards::test_guard_confidence_point_seven | PASS | - |  |
| 74 | test_guards_proof.py | TConfidenceGuards::test_guard_vision_40s_cap | PASS | - |  |
| 75 | test_guards_proof.py | TLivePathGuards::test_guard_live_needs_a_dry_run_first | PASS | - |  |
| 76 | test_guards_proof.py | TLivePathGuards::test_guard_models_check_is_fail_closed | PASS | - |  |
| 77 | test_guards_proof.py | TLivePathGuards::test_guard_no_other_live_path | PASS | - |  |
| 78 | test_guards_proof.py | TOrderGuards::test_guard_order_at_most_once_across_reboots | PASS | - |  |
| 79 | test_guards_proof.py | TOrderGuards::test_guard_order_expiry | PASS | - |  |
| 80 | test_guards_proof.py | TOrderGuards::test_guard_order_id_must_increase | PASS | - |  |
| 81 | test_machine_status.py | T::test_abort_alerts_135 | PASS | 135 |  |
| 82 | test_machine_status.py | T::test_checkpoint_file_atomic | PASS | - |  |
| 83 | test_machine_status.py | T::test_dry_never_posts_7_20 | PASS | 7, 20 |  |
| 84 | test_machine_status.py | T::test_failure_resets_streak_102 | PASS | 102 |  |
| 85 | test_machine_status.py | T::test_live_posts_and_verifies_94 | PASS | 94 |  |
| 86 | test_machine_status.py | T::test_live_unclear_is_uncertain_96 | PASS | 96 |  |
| 87 | test_machine_status.py | T::test_low_conf_stops_group_not_post_114 | PASS | 114 |  |
| 88 | test_machine_status.py | T::test_name_mismatch_stops_93 | PASS | 93 |  |
| 89 | test_machine_status.py | T::test_network_abort_after_retries_147 | PASS | 147 |  |
| 90 | test_machine_status.py | T::test_one_attempt_per_group_95 | PASS | 95 |  |
| 91 | test_machine_status.py | T::test_popup_closed_without_action_100 | PASS | 100 |  |
| 92 | test_machine_status.py | T::test_post_click_position_enforced | PASS | - |  |
| 93 | test_machine_status.py | T::test_resume_from_checkpoint_147_148 | PASS | 147, 148 |  |
| 94 | test_machine_status.py | T::test_retry_max_two_with_growing_gaps_146 | PASS | 146 |  |
| 95 | test_machine_status.py | T::test_session_three_failures_stop_103_105 | PASS | 103, 105 |  |
| 96 | test_machine_status.py | T::test_verification_aborts_23_24_143 | PASS | 23, 24, 143 |  |
| 97 | test_machine_status.py | TS::test_append_only_129 | PASS | 129 |  |
| 98 | test_machine_status.py | TS::test_backup_12 | PASS | 12 |  |
| 99 | test_machine_status.py | TS::test_daily_summary_130_131 | PASS | 130, 131 |  |
| 100 | test_machine_status.py | TS::test_prune_keeps_30_132 | PASS | 30, 132 |  |
| 101 | test_machine_status.py | TS::test_status_scrubs_9_17 | PASS | 9, 17 |  |
| 102 | test_machine_status.py | TS::test_weekly_133 | PASS | 133 |  |
| 103 | test_new_pieces.py | TBrowserAndNext::test_next_clicked_after_chip_when_calibrated | PASS | - |  |
| 104 | test_new_pieces.py | TBrowserAndNext::test_open_url_refuses_non_facebook_and_plain_http | PASS | - |  |
| 105 | test_new_pieces.py | TBrowserAndNext::test_open_url_uses_the_address_bar_not_clicks | PASS | - |  |
| 106 | test_new_pieces.py | TCalibrateAndPostKind::test_calibrate_check_mode_reports_anchors | PASS | - |  |
| 107 | test_new_pieces.py | TCalibrateAndPostKind::test_detect_post_kind_is_logged_not_acted_on | PASS | - |  |
| 108 | test_new_pieces.py | TClipboard::test_arabic_goes_to_clipboard_29_36 | PASS | 29, 36 |  |
| 109 | test_new_pieces.py | TConfigMerge::test_captions_and_update_come_from_config_json | PASS | - |  |
| 110 | test_new_pieces.py | TConfigMerge::test_chrome_profile_dir_may_come_from_config | PASS | - |  |
| 111 | test_new_pieces.py | TConfigMerge::test_config_json_cannot_loosen_a_guard | PASS | - |  |
| 112 | test_new_pieces.py | TDryWindows::test_exception_is_recorded_not_raised | PASS | - |  |
| 113 | test_new_pieces.py | TDryWindows::test_stop_on_session_abort_23_24 | PASS | 23, 24 |  |
| 114 | test_new_pieces.py | TDryWindows::test_ten_windows_table_124 | PASS | 124 |  |
| 115 | test_new_pieces.py | TFixes::test_fix1_caption_missing_for_that_page_stops_152x | PASS | - |  |
| 116 | test_new_pieces.py | TFixes::test_fix1_caption_of_its_own_page_is_typed | PASS | - |  |
| 117 | test_new_pieces.py | TFixes::test_fix1_group_without_page_refused | PASS | - |  |
| 118 | test_new_pieces.py | TFixes::test_fix2_model_down_does_not_burn_the_order | PASS | - |  |
| 119 | test_new_pieces.py | TFixes::test_fix3_resume_skips_steps_already_done | PASS | - |  |
| 120 | test_new_pieces.py | TFixes::test_fix4_unstable_screen_stops_the_group | PASS | - |  |
| 121 | test_new_pieces.py | TFixes::test_fix5_url_gate_refuses_lookalikes | PASS | - |  |
| 122 | test_new_pieces.py | TLogin::test_chip_is_its_own_item | PASS | - |  |
| 123 | test_new_pieces.py | TLogin::test_login_page_times_out | PASS | - |  |
| 124 | test_new_pieces.py | TLogin::test_login_waits_for_the_owner_and_checks_page_29_38 | PASS | 29, 38 |  |
| 125 | test_new_pieces.py | TModels::test_check_models_ok | PASS | - |  |
| 126 | test_new_pieces.py | TModels::test_check_models_primary_down | PASS | - |  |
| 127 | test_new_pieces.py | TModels::test_model_ids_are_the_3_4_2_ones | PASS | 3, 4, 2 |  |
| 128 | test_new_pieces.py | TMonitor::test_daily_cap | PASS | - |  |
| 129 | test_new_pieces.py | TMonitor::test_inactive_without_chat_28 | PASS | 28 |  |
| 130 | test_new_pieces.py | TMonitor::test_scrubs_key_17 | PASS | 17 |  |
| 131 | test_new_pieces.py | TMonitor::test_session_line_130 | PASS | 130 |  |
| 132 | test_new_pieces.py | TScreens::test_point_outside_box_fails | PASS | - |  |
| 133 | test_new_pieces.py | TScreens::test_refusal_case_passes_only_when_refused | PASS | - |  |
| 134 | test_new_pieces.py | TScreens::test_twenty_cases_all_pass_121 | PASS | 121 |  |
| 135 | test_new_pieces.py | TScreens::test_under_twenty_is_not_all_pass | PASS | - |  |
| 136 | test_planner_behavior.py | TB::test_click_inside_box | PASS | - |  |
| 137 | test_planner_behavior.py | TB::test_compare_10_windows_88_89 | PASS | 88, 89 |  |
| 138 | test_planner_behavior.py | TB::test_disclaimer_90 | PASS | 90 |  |
| 139 | test_planner_behavior.py | TB::test_gaps_never_repeat_85 | PASS | 85 |  |
| 140 | test_planner_behavior.py | TB::test_jitter_77 | PASS | 77 |  |
| 141 | test_planner_behavior.py | TB::test_mouse_curved_82 | PASS | 82 |  |
| 142 | test_planner_behavior.py | TB::test_pace_79 | PASS | 79 |  |
| 143 | test_planner_behavior.py | TB::test_profile_clipped_and_distinct_76_78 | PASS | 76, 78 |  |
| 144 | test_planner_behavior.py | TB::test_seed_unique_87 | PASS | 87 |  |
| 145 | test_planner_behavior.py | TB::test_step_order_guarded_84 | PASS | 84 |  |
| 146 | test_planner_behavior.py | TP::test_counter_diff_69_71 | PASS | 69, 71 |  |
| 147 | test_planner_behavior.py | TP::test_day1_66 | PASS | 66 |  |
| 148 | test_planner_behavior.py | TP::test_each_group_only_own_page_68 | PASS | 68 |  |
| 149 | test_planner_behavior.py | TP::test_overcap_detected_70 | PASS | 70 |  |
| 150 | test_planner_behavior.py | TP::test_plan_rules_57_62_64_68 | PASS | 57, 62, 64, 68 |  |
| 151 | test_planner_behavior.py | TP::test_plans_differ_65 | PASS | 65 |  |
| 152 | test_planner_behavior.py | TP::test_ramp_58_61 | PASS | 58, 61 |  |
| 153 | test_planner_behavior.py | TP::test_sleep_67 | PASS | 67 |  |
| 154 | test_requests_extra.py | TReq101::test_req101_missing_chrome_window_refuses | PASS | 101 |  |
| 155 | test_requests_extra.py | TReq106::test_req106_click_lands_inside_the_calibrated_box | PASS | 106 |  |
| 156 | test_requests_extra.py | TReq107::test_req107_vision_needs_snapshot_anchor_and_target | PASS | 107 |  |
| 157 | test_requests_extra.py | TReq110::test_req110_switches_to_fallback_after_errors | PASS | 110 |  |
| 158 | test_requests_extra.py | TReq117::test_req117_match_false_is_a_mismatch | PASS | 117 |  |
| 159 | test_requests_extra.py | TReq122::test_req122_session_vision_limit_stops | PASS | 122 |  |
| 160 | test_requests_extra.py | TReq128::test_req128_chat_id_comes_from_settings | PASS | 128 |  |
| 161 | test_requests_extra.py | TReq137::test_req137_every_result_is_recorded_with_its_mode | PASS | 137 |  |
| 162 | test_requests_extra.py | TReq139::test_req139_one_week_then_blocked | PASS | 139 |  |
| 163 | test_requests_extra.py | TReq141::test_req141_rejected_export_lists_the_right_states | PASS | 141 |  |
| 164 | test_requests_extra.py | TReq144::test_req144_mass_reject_threshold | PASS | 144 |  |
| 165 | test_requests_extra.py | TReq145::test_req145_corner_stop_and_categories | PASS | 145 |  |
| 166 | test_requests_extra.py | TReq25::test_req25_local_file_can_only_tighten | PASS | 25 |  |
| 167 | test_requests_extra.py | TReq32::test_req32_dedicated_profile_and_launch_args | PASS | 32 |  |
| 168 | test_requests_extra.py | TReq33::test_req33_session_expired_aborts_the_run | PASS | 33 |  |
| 169 | test_requests_extra.py | TReq39::test_req39_all_or_nothing_and_one_page | PASS | 39 |  |
| 170 | test_requests_extra.py | TReq47::test_req47_targetable_rules | PASS | 47 |  |
| 171 | test_requests_extra.py | TReq51::test_req51_duplicate_id_rejected_same_name_kept | PASS | 51 |  |
| 172 | test_requests_extra.py | TReq56::test_req56_exports_accepted_and_rejected | PASS | 56 |  |
| 173 | test_requests_extra.py | TReq63::test_req63_break_range_narrows_only | PASS | 63 |  |
| 174 | test_requests_extra.py | TReq73::test_req73_dry_plan_is_the_same_plan | PASS | 73 |  |
| 175 | test_requests_extra.py | TReq74::test_req74_numbers_come_from_settings | PASS | 74 |  |
| 176 | test_requests_extra.py | TReq75::test_req75_profile_inside_safe_ranges | PASS | 75 |  |
| 177 | test_requests_extra.py | TReq86::test_req86_end_style_varies_and_note_is_honest | PASS | 86 |  |
| 178 | test_requests_extra.py | TReq91::test_req91_open_page_navigates_to_the_group_url | PASS | 91 |  |
| 179 | test_store.py | T::test_clean_44_and_log | PASS | 44 |  |
| 180 | test_store.py | T::test_count_mismatch_45 | PASS | 45 |  |
| 181 | test_store.py | T::test_dry_changes_no_state | PASS | - |  |
| 182 | test_store.py | T::test_exports_48_49 | PASS | 48, 49 |  |
| 183 | test_store.py | T::test_import_checks_42 | PASS | 42 |  |
| 184 | test_store.py | T::test_join_pending_46 | PASS | 46 |  |
| 185 | test_store.py | T::test_mass_reject_142 | PASS | 142 |  |
| 186 | test_store.py | T::test_no_mixing_40 | PASS | 40 |  |
| 187 | test_store.py | T::test_once_per_day_53_and_uncertain_96 | PASS | 53, 96 |  |
| 188 | test_store.py | T::test_reimport_keeps_history_55 | PASS | 55 |  |
| 189 | test_store.py | T::test_reject_rules_138_140 | PASS | 138, 140 |  |
| 190 | test_store.py | T::test_rotation_52 | PASS | 52 |  |
| 191 | test_store.py | T::test_same_name_separate_43 | PASS | 43 |  |
| 192 | test_vision_image.py | TI::test_crop_119 | PASS | 119 |  |
| 193 | test_vision_image.py | TI::test_flow_157 | PASS | 157 |  |
| 194 | test_vision_image.py | TI::test_monitor_jpeg_124 | PASS | 124 |  |
| 195 | test_vision_image.py | TI::test_monitor_sampling_and_caps_123_125_126_127 | PASS | 123, 125, 126, 127 |  |
| 196 | test_vision_image.py | TI::test_real_change_is_unstable | PASS | - |  |
| 197 | test_vision_image.py | TI::test_video_only_change_is_stable_155_156 | PASS | 155, 156 |  |
| 198 | test_vision_image.py | TV::test_20_screen_test_121 | PASS | 20, 121 |  |
| 199 | test_vision_image.py | TV::test_bad_replies_113 | PASS | 113 |  |
| 200 | test_vision_image.py | TV::test_low_conf_one_retake_then_stop_151 | PASS | 151 |  |
| 201 | test_vision_image.py | TV::test_low_then_good_ok | PASS | - |  |
| 202 | test_vision_image.py | TV::test_mismatch_stops_109 | PASS | 109 |  |
| 203 | test_vision_image.py | TV::test_model_switch_80pct_111 | PASS | 111 |  |
| 204 | test_vision_image.py | TV::test_no_infinite_retry_120 | PASS | 120 |  |
| 205 | test_vision_image.py | TV::test_ok_returns_and_logs_118_154 | PASS | 118, 154 |  |
| 206 | test_vision_image.py | TV::test_repeated_slow_stops_session_154 | PASS | 154 |  |
| 207 | test_vision_image.py | TV::test_session_limit_120 | PASS | 120 |  |
| 208 | test_vision_image.py | TV::test_stale_snapshot_115 | PASS | 115 |  |
| 209 | test_vision_image.py | TV::test_three_inputs_required_112 | PASS | 112 |  |
| 210 | test_vision_image.py | TV::test_timeout_40_154 | PASS | 40, 154 |  |

# Test list

357 tests, 357 pass, 0 fail.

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
| 25 | test_adapters.py | TDriver::test_row_mismatch_stops_group_before_the_click_152 | PASS | 152 |  |
| 26 | test_adapters.py | TDriver::test_uncalibrated_chip_logs_once_and_does_not_refuse_152 | PASS | 152 |  |
| 27 | test_adapters.py | TGemini::test_bad_reply_refused_113 | PASS | 113 |  |
| 28 | test_adapters.py | TGemini::test_good_reply | PASS | - |  |
| 29 | test_adapters.py | TGemini::test_key_not_in_error_17 | PASS | 17 |  |
| 30 | test_adapters.py | TGemini::test_request_has_two_images_and_target_112 | PASS | 112 |  |
| 31 | test_adapters.py | TOrder::test_no_pubkey_refuses | PASS | - |  |
| 32 | test_adapters.py | TOrder::test_single_use_153 | PASS | 153 |  |
| 33 | test_adapters.py | TOrder::test_tampered_refused_20 | PASS | 20 |  |
| 34 | test_adapters.py | TOrder::test_valid_order_20_153 | PASS | 20, 153 |  |
| 35 | test_adapters.py | TOrder::test_wrong_key_expired_dry_kind | PASS | - |  |
| 36 | test_copy10.py | TCalibrationPrompts::test_every_required_control_prints_an_arabic_line_with_its_english_name | PASS | - |  |
| 37 | test_copy10.py | TCalibrationPrompts::test_the_line_is_printed_before_the_prompt_of_each_control | PASS | - |  |
| 38 | test_copy10.py | TCalibrationPrompts::test_the_two_optional_controls_say_they_are_optional | PASS | - |  |
| 39 | test_copy10.py | TCalibrationSkips::test_skipping_the_chip_and_the_next_button_is_clean | PASS | - |  |
| 40 | test_copy10.py | TMissingControls::test_a_calibrated_chip_is_still_an_extra_guard | PASS | - |  |
| 41 | test_copy10.py | TMissingControls::test_a_full_dry_group_runs_without_a_chip | PASS | - |  |
| 42 | test_copy10.py | TMissingControls::test_a_wrong_row_stops_the_group_without_retrying | PASS | - |  |
| 43 | test_copy10.py | TMissingControls::test_without_a_chip_the_run_does_not_refuse_and_logs_once | PASS | - |  |
| 44 | test_copy10.py | TMissingControls::test_without_next_the_run_does_not_refuse_and_logs_once | PASS | - |  |
| 45 | test_copy10.py | TRowGuard::test_a_different_row_refuses_before_the_click | PASS | - |  |
| 46 | test_copy10.py | TRowGuard::test_a_row_that_differs_only_in_spacing_and_case_still_matches | PASS | - |  |
| 47 | test_copy10.py | TRowGuard::test_an_unreadable_row_refuses_before_the_click | PASS | - |  |
| 48 | test_copy10.py | TRowGuard::test_no_calibrated_row_region_refuses | PASS | - |  |
| 49 | test_copy10.py | TRowGuard::test_row_guard_uses_the_same_comparison_as_the_chip_guard | PASS | - |  |
| 50 | test_copy10.py | TRowGuard::test_the_two_reads_come_from_two_fresh_screenshots | PASS | - |  |
| 51 | test_copy10.py | TRowGuard::test_the_typed_text_is_never_the_confirmation | PASS | - |  |
| 52 | test_copy10.py | TRowGuard::test_two_equal_reads_of_the_row_allow_the_click | PASS | - |  |
| 53 | test_copy11.py | TConfirmGroupIsHonest::test_the_machine_does_not_stop_a_group_for_a_chip_that_is_not_there_152 | PASS | 152 |  |
| 54 | test_copy11.py | TConfirmGroupIsHonest::test_the_machine_still_stops_on_a_false_match_93 | PASS | 93 |  |
| 55 | test_copy11.py | TConfirmGroupIsHonest::test_with_a_chip_name_matches_is_true_and_says_so | PASS | - |  |
| 56 | test_copy11.py | TConfirmGroupIsHonest::test_without_a_chip_name_matches_is_none_not_true | PASS | - |  |
| 57 | test_copy11.py | TDuplicateNames::test_an_empty_name_is_never_a_duplicate | PASS | - |  |
| 58 | test_copy11.py | TDuplicateNames::test_different_names_are_not_duplicates | PASS | - |  |
| 59 | test_copy11.py | TDuplicateNames::test_first_means_first_in_session_order_not_the_lowest_id | PASS | - |  |
| 60 | test_copy11.py | TDuplicateNames::test_planner_does_not_mutate_the_list_it_was_given | PASS | - |  |
| 61 | test_copy11.py | TDuplicateNames::test_spacing_tatweel_diacritics_and_case_are_the_same_name | PASS | - |  |
| 62 | test_copy11.py | TDuplicateNames::test_the_first_planned_group_with_a_name_is_kept_and_the_later_ones_skip_152 | PASS | 152 |  |
| 63 | test_copy11.py | TDuplicateNames::test_the_kept_group_is_never_skipped_so_it_can_post | PASS | - |  |
| 64 | test_copy11.py | TDuplicateNames::test_three_of_the_same_name_keep_the_first_and_skip_two | PASS | - |  |
| 65 | test_copy11.py | TRowRegionReason::test_a_missing_row_region_still_stops_with_its_own_reason | PASS | - |  |
| 66 | test_copy11.py | TRowRegionReason::test_a_tiny_chip_box_still_says_chip_region | PASS | - |  |
| 67 | test_copy11.py | TRowRegionReason::test_a_tiny_row_box_says_row_region_not_chip_region | PASS | - |  |
| 68 | test_copy11.py | TRowRegionReason::test_row_region_unknown_stops_the_group_without_a_retry | PASS | - |  |
| 69 | test_copy11.py | TScaffoldHasTheRowCases::test_the_chip_case_is_gone_and_the_row_cases_are_there_152 | PASS | 152 |  |
| 70 | test_copy11.py | TScaffoldHasTheRowCases::test_the_refusal_cases_are_still_all_there | PASS | - |  |
| 71 | test_copy11.py | TScreenRowCases::test_a_different_row_case_passes_only_when_it_refuses | PASS | - |  |
| 72 | test_copy11.py | TScreenRowCases::test_a_matching_row_passes | PASS | - |  |
| 73 | test_copy11.py | TScreenRowCases::test_an_unfilled_row_box_is_a_fail_not_a_pass | PASS | - |  |
| 74 | test_copy11.py | TScreenRowCases::test_an_unreadable_row_case | PASS | - |  |
| 75 | test_copy11.py | TScreenRowCases::test_the_question_is_the_one_the_driver_asks | PASS | - |  |
| 76 | test_copy11.py | TScreenRowCases::test_the_two_reads_can_disagree | PASS | - |  |
| 77 | test_copy11.py | TSessionSummary::test_the_count_is_in_the_summary_even_when_zero | PASS | - |  |
| 78 | test_copy11.py | TSessionSummary::test_the_first_duplicate_runs_and_the_later_one_is_logged_and_counted_152 | PASS | 152 |  |
| 79 | test_copy12.py | TAuditLongNumberInsideAHash::test_a_bare_long_number_is_still_a_hit | PASS | - |  |
| 80 | test_copy12.py | TAuditLongNumberInsideAHash::test_a_bare_number_next_to_a_hash_is_still_a_hit | PASS | - |  |
| 81 | test_copy12.py | TAuditLongNumberInsideAHash::test_the_same_digits_inside_a_sha256_are_not_a_hit | PASS | - |  |
| 82 | test_copy12.py | TCalibrateCheckOnEachScreen::test_a_control_that_does_not_match_on_its_own_screen_fails | PASS | - |  |
| 83 | test_copy12.py | TCalibrateCheckOnEachScreen::test_a_screen_never_opened_is_not_on_screen_and_a_checked_one_still_passes | PASS | - |  |
| 84 | test_copy12.py | TCalibrateCheckOnEachScreen::test_each_prompt_names_the_control_and_its_screen | PASS | - |  |
| 85 | test_copy12.py | TCalibrateCheckOnEachScreen::test_every_control_matching_on_its_own_screen_passes | PASS | - |  |
| 86 | test_copy12.py | TCalibrateCheckOnEachScreen::test_geometry_failure_stops_before_any_control_is_checked | PASS | - |  |
| 87 | test_copy12.py | TCalibrateCheckOnEachScreen::test_skipping_every_screen_is_a_failure | PASS | - |  |
| 88 | test_copy12.py | TGateBeforeAnyWindow::test_the_gate_passes_a_session_that_is_all_good | PASS | - |  |
| 89 | test_copy12.py | TGateBeforeAnyWindow::test_the_gate_refuses_and_names_the_page | PASS | - |  |
| 90 | test_copy12.py | TGateBeforeAnyWindow::test_the_gate_runs_before_the_driver_is_built | PASS | - |  |
| 91 | test_copy12.py | TPostUrl::test_a_group_url_is_refused_91 | PASS | 91 |  |
| 92 | test_copy12.py | TPostUrl::test_a_userinfo_part_and_a_strange_port_are_refused | PASS | - |  |
| 93 | test_copy12.py | TPostUrl::test_any_other_shape_is_refused | PASS | - |  |
| 94 | test_copy12.py | TPostUrl::test_check_pages_accepts_a_session_that_is_all_good | PASS | - |  |
| 95 | test_copy12.py | TPostUrl::test_check_pages_names_every_bad_page | PASS | - |  |
| 96 | test_copy12.py | TPostUrl::test_for_page_names_the_page_it_is_missing_for_91 | PASS | 91 |  |
| 97 | test_copy12.py | TPostUrl::test_for_page_returns_the_url_it_checked | PASS | - |  |
| 98 | test_copy12.py | TPostUrl::test_the_example_placeholder_is_not_usable | PASS | - |  |
| 99 | test_copy12.py | TPostUrl::test_the_other_refusals | PASS | - |  |
| 100 | test_copy12.py | TPostUrl::test_the_two_shapes_that_are_posts | PASS | - |  |
| 101 | test_copy12.py | TSessionNavigatesToThePost::test_no_navigation_in_a_session_is_a_group_url_91 | PASS | 91 |  |
| 102 | test_copy12.py | TSessionNavigatesToThePost::test_the_browser_itself_refuses_a_group_url_91 | PASS | 91 |  |
| 103 | test_copy12.py | TSessionNavigatesToThePost::test_the_driver_refuses_a_group_url_even_if_the_config_had_one | PASS | - |  |
| 104 | test_copy12.py | TSessionNavigatesToThePost::test_the_first_navigation_of_a_session_is_the_post_url_91 | PASS | 91 |  |
| 105 | test_copy12.py | TSessionNavigatesToThePost::test_the_kind_read_runs_on_the_post_of_that_page_91 | PASS | 91 |  |
| 106 | test_copy13.py | TASparseRowIsAValidRow::test_the_gate_passes_a_sparse_row_and_the_reads_accept_it | PASS | - |  |
| 107 | test_copy13.py | TCalibrateCheckIsTheSameForAnySearchTerm::test_a_strict_control_keeps_its_plain_ok_line | PASS | - |  |
| 108 | test_copy13.py | TCalibrateCheckIsTheSameForAnySearchTerm::test_an_empty_row_fails_the_check | PASS | - |  |
| 109 | test_copy13.py | TCalibrateCheckIsTheSameForAnySearchTerm::test_ok_first_result_with_two_different_search_terms | PASS | - |  |
| 110 | test_copy13.py | TCalibrateCheckIsTheSameForAnySearchTerm::test_the_prompt_asks_for_any_group_not_the_calibrated_one | PASS | - |  |
| 111 | test_copy13.py | TRowRefusals::test_a_row_of_another_group_refuses_and_clicks_nothing | PASS | - |  |
| 112 | test_copy13.py | TRowRefusals::test_no_row_refuses_before_any_vision_call | PASS | - |  |
| 113 | test_copy13.py | TRowRefusals::test_one_flat_block_is_not_a_rendered_row | PASS | - |  |
| 114 | test_copy13.py | TRowRefusals::test_the_machine_stops_the_group_on_the_first_missing_row | PASS | - |  |
| 115 | test_copy13.py | TRowShape::test_a_rendered_row_holds_ink | PASS | - |  |
| 116 | test_copy13.py | TRowShape::test_a_sparse_row_is_as_sparse_as_the_laptop_measured | PASS | - |  |
| 117 | test_copy13.py | TRowShape::test_an_empty_area_and_one_flat_block_are_not_rows | PASS | - |  |
| 118 | test_copy13.py | TRowShape::test_only_the_group_row_is_a_content_control | PASS | - |  |
| 119 | test_copy13.py | TRowShape::test_two_names_are_both_accepted_although_their_pixels_differ | PASS | - |  |
| 120 | test_copy13.py | TTheRowQuestionCannotParrotTheQuery::test_the_question_names_no_group_and_excludes_the_search_field | PASS | - |  |
| 121 | test_copy13.py | TTheShapeGateFailsClosedOnNumbers::test_a_rendered_row_passes | PASS | - |  |
| 122 | test_copy13.py | TTheShapeGateFailsClosedOnNumbers::test_a_single_short_glyph_clears_the_floor | PASS | - |  |
| 123 | test_copy13.py | TTheShapeGateFailsClosedOnNumbers::test_below_the_ink_floor_is_refused | PASS | - |  |
| 124 | test_copy13.py | TTheShapeGateFailsClosedOnNumbers::test_one_solid_fill_is_refused | PASS | - |  |
| 125 | test_copy13.py | TTheShapeGateFailsClosedOnNumbers::test_the_numbers_are_the_documented_ones | PASS | - |  |
| 126 | test_copy13.py | TTwoGroupNamesInOneSession::test_a_calibration_made_on_another_group_still_runs | PASS | - |  |
| 127 | test_copy13.py | TTwoGroupNamesInOneSession::test_a_strict_control_still_refuses_when_its_own_screen_changes | PASS | - |  |
| 128 | test_copy13.py | TTwoGroupNamesInOneSession::test_the_calibrated_pixels_would_have_refused_both_groups | PASS | - |  |
| 129 | test_copy13.py | TTwoGroupNamesInOneSession::test_the_row_is_verified_and_clicked_for_both_groups | PASS | - |  |
| 130 | test_copy13.py | TWhatTheShapeGateCannotSee::test_a_clipped_row_passes_the_gate_and_the_read_refuses_it | PASS | - |  |
| 131 | test_copy13.py | TWhatTheShapeGateCannotSee::test_a_loading_spinner_passes_the_gate_and_the_reads_refuse_it | PASS | - |  |
| 132 | test_copy13.py | TWhatTheShapeGateCannotSee::test_a_non_row_element_passes_the_gate_and_the_read_refuses_it | PASS | - |  |
| 133 | test_copy15.py | TTheComposerShotIsAttributable::test_a_dry_group_photographs_the_composer_and_names_it_for_the_group | PASS | - |  |
| 134 | test_copy15.py | TTheNameReadsGetTheCropOnly::test_the_chip_read_hands_the_model_the_crop_not_the_screen | PASS | - |  |
| 135 | test_copy15.py | TTheNameReadsGetTheCropOnly::test_the_post_kind_read_still_gets_the_whole_screen | PASS | - |  |
| 136 | test_copy15.py | TTheNameReadsGetTheCropOnly::test_the_row_read_hands_the_model_the_crop_not_the_screen | PASS | - |  |
| 137 | test_copy15.py | TTheRowClickShotIsAttributable::test_the_row_check_line_carries_the_planned_name | PASS | - |  |
| 138 | test_copy15.py | TTheRowClickShotIsAttributable::test_the_row_click_line_names_the_file_it_wrote | PASS | - |  |
| 139 | test_copy15.py | TTheRowClickShotIsAttributable::test_the_row_is_photographed_before_the_click_and_named_for_the_group | PASS | - |  |
| 140 | test_copy16.py | TCalibrateCheckReportsAMovingBox::test_a_box_that_moves_between_the_two_grabs_is_unstable_and_fails_the_check | PASS | - |  |
| 141 | test_copy16.py | TCalibrateCheckReportsAMovingBox::test_a_content_control_is_motion_checked_too | PASS | - |  |
| 142 | test_copy16.py | TCalibrateCheckReportsAMovingBox::test_a_still_box_keeps_its_ok_line_and_the_summary_keeps_its_shape | PASS | - |  |
| 143 | test_copy16.py | TCalibrateCheckReportsAMovingBox::test_a_still_row_reports_its_shape_and_passes | PASS | - |  |
| 144 | test_copy16.py | TCalibrateCheckReportsAMovingBox::test_the_two_grabs_are_one_point_two_seconds_apart | PASS | - |  |
| 145 | test_copy16.py | TTheDryRunReachesTheEnd::test_the_whole_flow_runs_on_a_post_whose_other_boxes_move | PASS | - |  |
| 146 | test_copy16.py | TTheStabilityCheckSamplesOneScreen::test_a_moving_control_on_its_own_screen_still_stops_the_group | PASS | - |  |
| 147 | test_copy16.py | TTheStabilityCheckSamplesOneScreen::test_a_step_whose_control_is_not_calibrated_has_nothing_to_settle | PASS | - |  |
| 148 | test_copy16.py | TTheStabilityCheckSamplesOneScreen::test_an_unknown_step_falls_back_to_every_control | PASS | - |  |
| 149 | test_copy16.py | TTheStabilityCheckSamplesOneScreen::test_each_step_samples_the_screen_it_acts_on | PASS | - |  |
| 150 | test_copy16.py | TTheStabilityCheckSamplesOneScreen::test_open_page_grabs_nothing_and_has_nothing_to_settle | PASS | - |  |
| 151 | test_copy16.py | TTheStabilityCheckSamplesOneScreen::test_the_old_way_of_sampling_every_box_would_have_stopped_the_run | PASS | - |  |
| 152 | test_copy16.py | TTheStabilityCheckSamplesOneScreen::test_the_post_screen_samples_only_the_share_button | PASS | - |  |
| 153 | test_copy6.py | TCalibrationReport::test_calibration_kind_is_recorded_for_reel | PASS | - |  |
| 154 | test_copy6.py | TCalibrationReport::test_calibration_writes_the_report_fields_and_anchor_images | PASS | - |  |
| 155 | test_copy6.py | TPostKind::test_calibration_of_another_kind_is_refused | PASS | - |  |
| 156 | test_copy6.py | TPostKind::test_matching_kind_passes | PASS | - |  |
| 157 | test_copy6.py | TPostKind::test_observed_kind_must_match_the_configured_kind | PASS | - |  |
| 158 | test_copy6.py | TPostKind::test_unknown_observed_kind_is_logged_not_guessed | PASS | - |  |
| 159 | test_copy6.py | TRollback::test_list_backups_and_dry_run | PASS | - |  |
| 160 | test_copy6.py | TRollback::test_rollback_restores_and_snapshots_first | PASS | - |  |
| 161 | test_copy6.py | TUpdateGate::test_good_release_installs_and_backs_up_the_replaced_file | PASS | - |  |
| 162 | test_copy6.py | TUpdateGate::test_tampered_release_is_refused_before_any_overwrite | PASS | - |  |
| 163 | test_copy7.py | TBridgeSpawn::test_bridge_source_has_no_live_flag | PASS | - |  |
| 164 | test_copy7.py | TBridgeSpawn::test_spawn_never_builds_a_live_command_line | PASS | - |  |
| 165 | test_copy7.py | TCaptionShape::test_a_list_caption_is_an_error_not_the_first_variant | PASS | - |  |
| 166 | test_copy7.py | TCaptionShape::test_a_string_caption_is_used | PASS | - |  |
| 167 | test_copy7.py | TCaptionShape::test_post_kind_comment_no_longer_says_it_never_changes_a_click | PASS | - |  |
| 168 | test_copy7.py | TDryRunGate::test_every_page_needs_its_own_successful_dry_run | PASS | - |  |
| 169 | test_copy7.py | TDryRunGate::test_failed_dry_attempt_does_not_open_the_gate | PASS | - |  |
| 170 | test_copy7.py | TKeyImport::test_json_source_is_imported_without_printing_the_key | PASS | - |  |
| 171 | test_copy7.py | TKeyImport::test_json_without_a_key_is_refused | PASS | - |  |
| 172 | test_copy7.py | TKeyImport::test_missing_source_is_refused | PASS | - |  |
| 173 | test_copy7.py | TKeyImport::test_plain_key_file_is_imported | PASS | - |  |
| 174 | test_copy7.py | TNoPersonalData::test_no_real_chat_id_in_the_tree | PASS | - |  |
| 175 | test_copy8.py | TAuditGate::test_a_short_placeholder_id_inside_a_url_is_not_a_hit | PASS | - |  |
| 176 | test_copy8.py | TAuditGate::test_a_signing_key_is_caught_in_every_form | PASS | - |  |
| 177 | test_copy8.py | TAuditGate::test_each_rule_name_is_reported | PASS | - |  |
| 178 | test_copy8.py | TAuditGate::test_every_secret_pattern_is_caught | PASS | - |  |
| 179 | test_copy8.py | TAuditGate::test_evidence_says_no_push_happens_without_the_audit | PASS | - |  |
| 180 | test_copy8.py | TAuditGate::test_list_rules_shows_the_exact_patterns | PASS | - |  |
| 181 | test_copy8.py | TAuditGate::test_paths_that_never_leave_the_laptop_are_refused | PASS | - |  |
| 182 | test_copy8.py | TAuditGate::test_real_personal_data_is_caught | PASS | - |  |
| 183 | test_copy8.py | TAuditGate::test_the_shipped_tree_passes_the_gate | PASS | - |  |
| 184 | test_copy8.py | TAuditGate::test_the_staged_index_is_checked_before_a_push | PASS | - |  |
| 185 | test_copy8.py | TImportPrivacy::test_the_import_result_holds_no_run_of_key_characters | PASS | - |  |
| 186 | test_copy8.py | TImportPrivacy::test_the_key_import_doc_names_the_whole_chain | PASS | - |  |
| 187 | test_copy8.py | TImportPrivacy::test_the_printed_import_line_holds_no_run_of_key_characters | PASS | - |  |
| 188 | test_copy8.py | TManifestTreeHash::test_one_changed_byte_changes_the_tree_hash | PASS | - |  |
| 189 | test_copy8.py | TManifestTreeHash::test_the_manifest_states_a_tree_hash_that_recomputes | PASS | - |  |
| 190 | test_copy9.py | TConvert::test_a_bad_row_is_named_and_kept_out | PASS | - |  |
| 191 | test_copy9.py | TConvert::test_duplicate_empty_name_and_missing_page_are_each_named | PASS | - |  |
| 192 | test_copy9.py | TConvert::test_rows_are_grouped_by_page_with_a_url_built_from_the_id | PASS | - |  |
| 193 | test_copy9.py | TImport342::test_a_group_that_belongs_to_another_page_is_refused | PASS | - |  |
| 194 | test_copy9.py | TImport342::test_a_second_run_updates_instead_of_duplicating | PASS | - |  |
| 195 | test_copy9.py | TImport342::test_it_imports_every_page_in_one_run | PASS | - |  |
| 196 | test_copy9.py | TImport342::test_missing_source_and_empty_file_are_named | PASS | - |  |
| 197 | test_copy9.py | TImport342::test_one_bad_row_imports_nothing | PASS | - |  |
| 198 | test_copy9.py | TImport342::test_the_default_source_is_the_3_4_2_program_folder | PASS | 3, 4, 2 |  |
| 199 | test_copy9.py | TImport342Cli::test_the_command_prints_one_line_per_page_and_a_total | PASS | - |  |
| 200 | test_copy9.py | TImport342Cli::test_the_command_refuses_a_bad_row_and_imports_nothing | PASS | - |  |
| 201 | test_copy9.py | TImport342Cli::test_the_missing_source_message_says_where_it_looked | PASS | - |  |
| 202 | test_guards.py | T::test_autostart_153 | PASS | 153 |  |
| 203 | test_guards.py | T::test_chip_guard_152 | PASS | 152 |  |
| 204 | test_guards.py | T::test_conf_gate_151 | PASS | 151 |  |
| 205 | test_guards.py | T::test_orders_20 | PASS | 20 |  |
| 206 | test_guards.py | T::test_post_click_151_20 | PASS | 151, 20 |  |
| 207 | test_guards.py | T::test_scrub_17 | PASS | 17 |  |
| 208 | test_guards.py | T::test_settings_no_live_flag | PASS | - |  |
| 209 | test_guards.py | T::test_stability_155_157 | PASS | 155, 157 |  |
| 210 | test_guards.py | T::test_timeout_154 | PASS | 154 |  |
| 211 | test_guards_proof.py | TBridgeGuards::test_guard_bridge_at_most_once_across_reboots | PASS | - |  |
| 212 | test_guards_proof.py | TBridgeGuards::test_guard_bridge_domain_is_fbshare_cmd_v1 | PASS | - |  |
| 213 | test_guards_proof.py | TBridgeGuards::test_guard_bridge_expiry | PASS | - |  |
| 214 | test_guards_proof.py | TBridgeGuards::test_guard_command_key_is_not_the_update_key | PASS | - |  |
| 215 | test_guards_proof.py | TBridgeGuards::test_guard_no_remote_live_start | PASS | - |  |
| 216 | test_guards_proof.py | TClipboardGuard::test_guard_clipboard_restored_after_arabic_paste | PASS | - |  |
| 217 | test_guards_proof.py | TConfidenceGuards::test_guard_chip_is_not_the_search_box | PASS | - |  |
| 218 | test_guards_proof.py | TConfidenceGuards::test_guard_confidence_point_seven | PASS | - |  |
| 219 | test_guards_proof.py | TConfidenceGuards::test_guard_vision_40s_cap | PASS | - |  |
| 220 | test_guards_proof.py | TLivePathGuards::test_guard_live_needs_a_dry_run_first | PASS | - |  |
| 221 | test_guards_proof.py | TLivePathGuards::test_guard_models_check_is_fail_closed | PASS | - |  |
| 222 | test_guards_proof.py | TLivePathGuards::test_guard_no_other_live_path | PASS | - |  |
| 223 | test_guards_proof.py | TOrderGuards::test_guard_order_at_most_once_across_reboots | PASS | - |  |
| 224 | test_guards_proof.py | TOrderGuards::test_guard_order_expiry | PASS | - |  |
| 225 | test_guards_proof.py | TOrderGuards::test_guard_order_id_must_increase | PASS | - |  |
| 226 | test_machine_status.py | T::test_abort_alerts_135 | PASS | 135 |  |
| 227 | test_machine_status.py | T::test_checkpoint_file_atomic | PASS | - |  |
| 228 | test_machine_status.py | T::test_dry_never_posts_7_20 | PASS | 7, 20 |  |
| 229 | test_machine_status.py | T::test_failure_resets_streak_102 | PASS | 102 |  |
| 230 | test_machine_status.py | T::test_live_posts_and_verifies_94 | PASS | 94 |  |
| 231 | test_machine_status.py | T::test_live_unclear_is_uncertain_96 | PASS | 96 |  |
| 232 | test_machine_status.py | T::test_low_conf_stops_group_not_post_114 | PASS | 114 |  |
| 233 | test_machine_status.py | T::test_name_mismatch_stops_93 | PASS | 93 |  |
| 234 | test_machine_status.py | T::test_network_abort_after_retries_147 | PASS | 147 |  |
| 235 | test_machine_status.py | T::test_one_attempt_per_group_95 | PASS | 95 |  |
| 236 | test_machine_status.py | T::test_popup_closed_without_action_100 | PASS | 100 |  |
| 237 | test_machine_status.py | T::test_post_click_position_enforced | PASS | - |  |
| 238 | test_machine_status.py | T::test_resume_from_checkpoint_147_148 | PASS | 147, 148 |  |
| 239 | test_machine_status.py | T::test_retry_max_two_with_growing_gaps_146 | PASS | 146 |  |
| 240 | test_machine_status.py | T::test_session_three_failures_stop_103_105 | PASS | 103, 105 |  |
| 241 | test_machine_status.py | T::test_verification_aborts_23_24_143 | PASS | 23, 24, 143 |  |
| 242 | test_machine_status.py | TS::test_append_only_129 | PASS | 129 |  |
| 243 | test_machine_status.py | TS::test_backup_12 | PASS | 12 |  |
| 244 | test_machine_status.py | TS::test_daily_summary_130_131 | PASS | 130, 131 |  |
| 245 | test_machine_status.py | TS::test_prune_keeps_30_132 | PASS | 30, 132 |  |
| 246 | test_machine_status.py | TS::test_status_scrubs_9_17 | PASS | 9, 17 |  |
| 247 | test_machine_status.py | TS::test_weekly_133 | PASS | 133 |  |
| 248 | test_new_pieces.py | TBrowserAndNext::test_next_clicked_after_chip_when_calibrated | PASS | - |  |
| 249 | test_new_pieces.py | TBrowserAndNext::test_open_url_refuses_a_group_page_91 | PASS | 91 |  |
| 250 | test_new_pieces.py | TBrowserAndNext::test_open_url_refuses_non_facebook_and_plain_http | PASS | - |  |
| 251 | test_new_pieces.py | TBrowserAndNext::test_open_url_uses_the_address_bar_not_clicks | PASS | - |  |
| 252 | test_new_pieces.py | TCalibrateAndPostKind::test_calibrate_check_mode_reports_anchors | PASS | - |  |
| 253 | test_new_pieces.py | TCalibrateAndPostKind::test_detect_post_kind_is_logged_not_acted_on | PASS | - |  |
| 254 | test_new_pieces.py | TClipboard::test_arabic_goes_to_clipboard_29_36 | PASS | 29, 36 |  |
| 255 | test_new_pieces.py | TConfigMerge::test_captions_and_update_come_from_config_json | PASS | - |  |
| 256 | test_new_pieces.py | TConfigMerge::test_chrome_profile_dir_may_come_from_config | PASS | - |  |
| 257 | test_new_pieces.py | TConfigMerge::test_config_json_cannot_loosen_a_guard | PASS | - |  |
| 258 | test_new_pieces.py | TDryWindows::test_exception_is_recorded_not_raised | PASS | - |  |
| 259 | test_new_pieces.py | TDryWindows::test_stop_on_session_abort_23_24 | PASS | 23, 24 |  |
| 260 | test_new_pieces.py | TDryWindows::test_ten_windows_table_124 | PASS | 124 |  |
| 261 | test_new_pieces.py | TFixes::test_fix1_caption_missing_for_that_page_stops_152x | PASS | - |  |
| 262 | test_new_pieces.py | TFixes::test_fix1_caption_of_its_own_page_is_typed | PASS | - |  |
| 263 | test_new_pieces.py | TFixes::test_fix1_group_without_page_refused | PASS | - |  |
| 264 | test_new_pieces.py | TFixes::test_fix2_model_down_does_not_burn_the_order | PASS | - |  |
| 265 | test_new_pieces.py | TFixes::test_fix3_resume_skips_steps_already_done | PASS | - |  |
| 266 | test_new_pieces.py | TFixes::test_fix4_unstable_screen_stops_the_group | PASS | - |  |
| 267 | test_new_pieces.py | TFixes::test_fix5_url_gate_refuses_lookalikes | PASS | - |  |
| 268 | test_new_pieces.py | TLogin::test_chip_is_its_own_item | PASS | - |  |
| 269 | test_new_pieces.py | TLogin::test_login_page_times_out | PASS | - |  |
| 270 | test_new_pieces.py | TLogin::test_login_waits_for_the_owner_and_checks_page_29_38 | PASS | 29, 38 |  |
| 271 | test_new_pieces.py | TModels::test_check_models_ok | PASS | - |  |
| 272 | test_new_pieces.py | TModels::test_check_models_primary_down | PASS | - |  |
| 273 | test_new_pieces.py | TModels::test_model_ids_are_the_3_4_2_ones | PASS | 3, 4, 2 |  |
| 274 | test_new_pieces.py | TMonitor::test_daily_cap | PASS | - |  |
| 275 | test_new_pieces.py | TMonitor::test_inactive_without_chat_28 | PASS | 28 |  |
| 276 | test_new_pieces.py | TMonitor::test_scrubs_key_17 | PASS | 17 |  |
| 277 | test_new_pieces.py | TMonitor::test_session_line_130 | PASS | 130 |  |
| 278 | test_new_pieces.py | TScreens::test_point_outside_box_fails | PASS | - |  |
| 279 | test_new_pieces.py | TScreens::test_refusal_case_passes_only_when_refused | PASS | - |  |
| 280 | test_new_pieces.py | TScreens::test_twenty_cases_all_pass_121 | PASS | 121 |  |
| 281 | test_new_pieces.py | TScreens::test_under_twenty_is_not_all_pass | PASS | - |  |
| 282 | test_planner_behavior.py | TB::test_click_inside_box | PASS | - |  |
| 283 | test_planner_behavior.py | TB::test_compare_10_windows_88_89 | PASS | 88, 89 |  |
| 284 | test_planner_behavior.py | TB::test_disclaimer_90 | PASS | 90 |  |
| 285 | test_planner_behavior.py | TB::test_gaps_never_repeat_85 | PASS | 85 |  |
| 286 | test_planner_behavior.py | TB::test_jitter_77 | PASS | 77 |  |
| 287 | test_planner_behavior.py | TB::test_mouse_curved_82 | PASS | 82 |  |
| 288 | test_planner_behavior.py | TB::test_pace_79 | PASS | 79 |  |
| 289 | test_planner_behavior.py | TB::test_profile_clipped_and_distinct_76_78 | PASS | 76, 78 |  |
| 290 | test_planner_behavior.py | TB::test_seed_unique_87 | PASS | 87 |  |
| 291 | test_planner_behavior.py | TB::test_step_order_guarded_84 | PASS | 84 |  |
| 292 | test_planner_behavior.py | TP::test_counter_diff_69_71 | PASS | 69, 71 |  |
| 293 | test_planner_behavior.py | TP::test_day1_66 | PASS | 66 |  |
| 294 | test_planner_behavior.py | TP::test_each_group_only_own_page_68 | PASS | 68 |  |
| 295 | test_planner_behavior.py | TP::test_overcap_detected_70 | PASS | 70 |  |
| 296 | test_planner_behavior.py | TP::test_plan_rules_57_62_64_68 | PASS | 57, 62, 64, 68 |  |
| 297 | test_planner_behavior.py | TP::test_plans_differ_65 | PASS | 65 |  |
| 298 | test_planner_behavior.py | TP::test_ramp_58_61 | PASS | 58, 61 |  |
| 299 | test_planner_behavior.py | TP::test_sleep_67 | PASS | 67 |  |
| 300 | test_requests_extra.py | TReq101::test_req101_missing_chrome_window_refuses | PASS | 101 |  |
| 301 | test_requests_extra.py | TReq106::test_req106_click_lands_inside_the_calibrated_box | PASS | 106 |  |
| 302 | test_requests_extra.py | TReq107::test_req107_vision_needs_snapshot_anchor_and_target | PASS | 107 |  |
| 303 | test_requests_extra.py | TReq110::test_req110_switches_to_fallback_after_errors | PASS | 110 |  |
| 304 | test_requests_extra.py | TReq117::test_req117_match_false_is_a_mismatch | PASS | 117 |  |
| 305 | test_requests_extra.py | TReq122::test_req122_session_vision_limit_stops | PASS | 122 |  |
| 306 | test_requests_extra.py | TReq128::test_req128_chat_id_comes_from_settings | PASS | 128 |  |
| 307 | test_requests_extra.py | TReq137::test_req137_every_result_is_recorded_with_its_mode | PASS | 137 |  |
| 308 | test_requests_extra.py | TReq139::test_req139_one_week_then_blocked | PASS | 139 |  |
| 309 | test_requests_extra.py | TReq141::test_req141_rejected_export_lists_the_right_states | PASS | 141 |  |
| 310 | test_requests_extra.py | TReq144::test_req144_mass_reject_threshold | PASS | 144 |  |
| 311 | test_requests_extra.py | TReq145::test_req145_corner_stop_and_categories | PASS | 145 |  |
| 312 | test_requests_extra.py | TReq25::test_req25_local_file_can_only_tighten | PASS | 25 |  |
| 313 | test_requests_extra.py | TReq32::test_req32_dedicated_profile_and_launch_args | PASS | 32 |  |
| 314 | test_requests_extra.py | TReq33::test_req33_session_expired_aborts_the_run | PASS | 33 |  |
| 315 | test_requests_extra.py | TReq39::test_req39_all_or_nothing_and_one_page | PASS | 39 |  |
| 316 | test_requests_extra.py | TReq47::test_req47_targetable_rules | PASS | 47 |  |
| 317 | test_requests_extra.py | TReq51::test_req51_duplicate_id_rejected_same_name_kept | PASS | 51 |  |
| 318 | test_requests_extra.py | TReq56::test_req56_exports_accepted_and_rejected | PASS | 56 |  |
| 319 | test_requests_extra.py | TReq63::test_req63_break_range_narrows_only | PASS | 63 |  |
| 320 | test_requests_extra.py | TReq73::test_req73_dry_plan_is_the_same_plan | PASS | 73 |  |
| 321 | test_requests_extra.py | TReq74::test_req74_numbers_come_from_settings | PASS | 74 |  |
| 322 | test_requests_extra.py | TReq75::test_req75_profile_inside_safe_ranges | PASS | 75 |  |
| 323 | test_requests_extra.py | TReq86::test_req86_end_style_varies_and_note_is_honest | PASS | 86 |  |
| 324 | test_requests_extra.py | TReq91::test_req91_a_page_without_a_post_url_refuses_before_navigating | PASS | 91 |  |
| 325 | test_requests_extra.py | TReq91::test_req91_open_page_navigates_to_the_post_url | PASS | 91 |  |
| 326 | test_store.py | T::test_clean_44_and_log | PASS | 44 |  |
| 327 | test_store.py | T::test_count_mismatch_45 | PASS | 45 |  |
| 328 | test_store.py | T::test_dry_changes_no_state | PASS | - |  |
| 329 | test_store.py | T::test_exports_48_49 | PASS | 48, 49 |  |
| 330 | test_store.py | T::test_import_checks_42 | PASS | 42 |  |
| 331 | test_store.py | T::test_join_pending_46 | PASS | 46 |  |
| 332 | test_store.py | T::test_mass_reject_142 | PASS | 142 |  |
| 333 | test_store.py | T::test_no_mixing_40 | PASS | 40 |  |
| 334 | test_store.py | T::test_once_per_day_53_and_uncertain_96 | PASS | 53, 96 |  |
| 335 | test_store.py | T::test_reimport_keeps_history_55 | PASS | 55 |  |
| 336 | test_store.py | T::test_reject_rules_138_140 | PASS | 138, 140 |  |
| 337 | test_store.py | T::test_rotation_52 | PASS | 52 |  |
| 338 | test_store.py | T::test_same_name_separate_43 | PASS | 43 |  |
| 339 | test_vision_image.py | TI::test_crop_119 | PASS | 119 |  |
| 340 | test_vision_image.py | TI::test_flow_157 | PASS | 157 |  |
| 341 | test_vision_image.py | TI::test_monitor_jpeg_124 | PASS | 124 |  |
| 342 | test_vision_image.py | TI::test_monitor_sampling_and_caps_123_125_126_127 | PASS | 123, 125, 126, 127 |  |
| 343 | test_vision_image.py | TI::test_real_change_is_unstable | PASS | - |  |
| 344 | test_vision_image.py | TI::test_video_only_change_is_stable_155_156 | PASS | 155, 156 |  |
| 345 | test_vision_image.py | TV::test_20_screen_test_121 | PASS | 20, 121 |  |
| 346 | test_vision_image.py | TV::test_bad_replies_113 | PASS | 113 |  |
| 347 | test_vision_image.py | TV::test_low_conf_one_retake_then_stop_151 | PASS | 151 |  |
| 348 | test_vision_image.py | TV::test_low_then_good_ok | PASS | - |  |
| 349 | test_vision_image.py | TV::test_mismatch_stops_109 | PASS | 109 |  |
| 350 | test_vision_image.py | TV::test_model_switch_80pct_111 | PASS | 111 |  |
| 351 | test_vision_image.py | TV::test_no_infinite_retry_120 | PASS | 120 |  |
| 352 | test_vision_image.py | TV::test_ok_returns_and_logs_118_154 | PASS | 118, 154 |  |
| 353 | test_vision_image.py | TV::test_repeated_slow_stops_session_154 | PASS | 154 |  |
| 354 | test_vision_image.py | TV::test_session_limit_120 | PASS | 120 |  |
| 355 | test_vision_image.py | TV::test_stale_snapshot_115 | PASS | 115 |  |
| 356 | test_vision_image.py | TV::test_three_inputs_required_112 | PASS | 112 |  |
| 357 | test_vision_image.py | TV::test_timeout_40_154 | PASS | 40, 154 |  |

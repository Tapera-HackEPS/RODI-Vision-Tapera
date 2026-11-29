# Graph Report - HackEPS-26  (2026-11-29)

## Corpus Check
- 163 files · ~63,685 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 17 file(s) not represented in the graph (top: (none) 7, .pptx 4, .dockerignore 2)

## Summary
- 1486 nodes · 3955 edges · 90 communities (64 shown, 26 thin omitted)
- Extraction: 94% EXTRACTED · 6% INFERRED · 0% AMBIGUOUS · INFERRED: 235 edges (avg confidence: 0.92)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `619fe63a`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- builder.py
- test_measure.py
- damage/video.py
- render_scene
- pytest
- package.json
- test_tread_geometry.py
- v1.py
- cli.py
- SizeInfo
- find_grooves
- test_ai.py
- inspections.py
- routers/video.py
- client.ts
- ProviderError
- cv2
- measure.py
- test_read_sidewall.py
- web
- json
- upload_tread
- damages.py
- read_sidewall.py
- MobileApp.tsx
- test_tread.py
- Rodi Vision
- get_provider
- VisionProvider
- decode_dot
- paddle_engine.py
- DamageStep.tsx
- TyreStep.tsx
- test_auth.py
- main
- DamageStep.test.tsx
- test_video_api.py
- test_video.py
- io.py
- auth.tsx
- main.tsx
- Rodi Vision — Instrucciones para agente de programación (Gemini API)
- preprocess_variants
- DashboardApp.tsx
- calibrate.py
- test_cli_l3.py
- dashboard.py
- compilerOptions
- _Vote
- tyres.py
- test_reports.py
- test_cli_l3_coin.py
- parse_sidewall_text
- quality.py
- LiveCamera.tsx
- CLAUDE.md
- MockProvider
- eval_l5.py
- models.py
- DiskCache
- test_dashboard.py
- rodi-core
- make-cert.sh
- deploy.sh
- make-password.sh
- tunnel.sh
- propuesta_stack_tecnico.md
- docker-smoke.sh
- auth.py
- create_app
- upload_sidewall
- app/schemas.py
- test_inspections.py
- api/tests/conftest.py
- test_uploads.py

## God Nodes (most connected - your core abstractions)
1. `render_scene()` - 61 edges
2. `Calibration` - 51 edges
3. `Envelope` - 44 edges
4. `detect_card()` - 37 edges
5. `measure_tread()` - 35 edges
6. `build_report()` - 28 edges
7. `ProviderError` - 27 edges
8. `main()` - 26 edges
9. `check_quality()` - 26 edges
10. `detect_video_damage()` - 25 edges

## Surprising Connections (you probably didn't know these)
- `Nivel 3: profundidad del dibujo (perfil lateral + tarjeta ArUco)` --references--> `traffic_light()`  [INFERRED]
  scoring/README.md → core/rodi_core/rules/traffic_light.py
- `test_coin_photo_updates_only_its_zone()` --calls--> `coin_scene()`  [INFERRED]
  api/tests/test_tread.py → core/tests/coin_synth.py
- `video_damage_detector()` --calls--> `get_provider()`  [INFERRED]
  api/app/routers/video.py → core/rodi_core/ai/provider.py
- `video_damage_detector()` --calls--> `Settings`  [INFERRED]
  api/app/routers/video.py → core/rodi_core/config.py
- `upload_video()` --indirect_call--> `extract_keyframes()`  [INFERRED]
  api/app/routers/video.py → core/rodi_core/damage/video.py

## Import Cycles
- None detected.

## Communities (90 total, 26 thin omitted)

### Community 0 - "builder.py"
Cohesion: 0.06
Nodes (67): get_media(), intake(), media_url(), report(), report_model(), vocab(), build_report(), car_diagram_svg() (+59 more)

### Community 1 - "test_measure.py"
Cohesion: 0.16
Nodes (32): Calibration, ImageDiag, measure_tread(), _Shot, render_scene(), _fake_shots(), fake(), test_all_bad_is_partial_with_nulls() (+24 more)

### Community 2 - "damage/video.py"
Cohesion: 0.17
Nodes (12): video_damage_detector(), _box(), _clock(), _confidence(), detect_video_damage(), _hints(), _jpeg(), _sharpness() (+4 more)

### Community 3 - "render_scene"
Cohesion: 0.08
Nodes (24): CardSpec, marker_corners_mm(), render_card(), _text(), crown_y(), homography_for(), _jacobian(), _top_edge() (+16 more)

### Community 4 - "pytest"
Cohesion: 0.10
Nodes (29): CoinShot, _edge_support(), _find_coin(), _fit_circle(), _largest_gap(), measure_coin_shot(), measure_tread_coin(), _radial_edges() (+21 more)

### Community 5 - "package.json"
Cohesion: 0.06
Nodes (38): dependencies, @auth0/auth0-react@^2.30.0, react@^19.3.1, react-dom@^19.3.1, react-router-dom@^7.18.7, devDependencies, jsdom@^31.0.1, @testing-library/jest-dom@^8.0.0 (+30 more)

### Community 6 - "test_tread_geometry.py"
Cohesion: 0.14
Nodes (35): check_quality(), detect_card(), rectify(), _contrast(), _errors(), _measure(), _rescale(), test_blur_5_tilted_rejected_as_blurry() (+27 more)

### Community 7 - "v1.py"
Cohesion: 0.14
Nodes (17): reasons_es(), test_manual_override_survives_later_failed_ocr(), test_sidewall_failed_keeps_fields_empty(), to_grader_format(), main(), Envelope, Flags, L1Result (+9 more)

### Community 8 - "cli.py"
Cohesion: 0.12
Nodes (15): _check_out_dir(), _coin_failed(), _coin_zones(), _emit(), _failed(), _l3_calibration(), _measure_l3_coin(), _run_l1() (+7 more)

### Community 9 - "SizeInfo"
Cohesion: 0.13
Nodes (23): SizeInfo, _digitish(), _first_partial(), _first_plausible(), is_plausible(), normalize_ocr_text(), parse_size(), _plausible_dims() (+15 more)

### Community 10 - "find_grooves"
Cohesion: 0.14
Nodes (15): find_grooves(), ransac_polyfit(), _running_max(), _runs(), _apply(), _detector(), _find_markers(), _markers_at() (+7 more)

### Community 11 - "test_ai.py"
Cohesion: 0.12
Nodes (19): FakeAPIError, FakeClient, FakeModels, FakeResponse, gemini(), test_gemini_httpx_connect_error_retried(), test_gemini_httpx_timeout_retried_3_times(), test_gemini_malformed_json_raises_provider_error() (+11 more)

### Community 12 - "inspections.py"
Cohesion: 0.30
Nodes (10): Inspection, create_inspection(), get_inspection(), get_vocab(), InspectionIn, list_inspections(), load_out(), patch_inspection() (+2 more)

### Community 13 - "routers/video.py"
Cohesion: 0.10
Nodes (12): Media, VideoFrame, analyse(), FrameOut, frames_of(), list_frames(), save_video(), upload_video() (+4 more)

### Community 14 - "client.ts"
Cohesion: 0.09
Nodes (23): ApiError, authHeaders(), detailMessage(), openIntake(), PYDANTIC_ES, req(), TokenGetter, Damage (+15 more)

### Community 15 - "ProviderError"
Cohesion: 0.26
Nodes (5): GeminiProvider, prepare_image(), ProviderError, test_prepare_image_invalid_raises_provider_error(), test_prepare_image_strips_exif_and_resizes()

### Community 16 - "cv2"
Cohesion: 0.19
Nodes (8): build_page(), main(), rect_row_to_y_mm(), extract_profile(), _gray(), _lightness(), _nan_median(), rubber_mask()

### Community 17 - "measure.py"
Cohesion: 0.09
Nodes (21): traffic_light(), apply_calibration(), Groove, assemble(), _confidence(), fuse_zone(), _measure_shot(), _profile_reason() (+13 more)

### Community 18 - "test_read_sidewall.py"
Cohesion: 0.10
Nodes (16): sidewall_reader(), get_ocr_engine(), FakeEngine, ribbed_sidewall(), test_confidence_ignores_junk_tokens(), test_majority_beats_single_noisy_read(), test_no_provider_no_text_failed(), test_paddle_falls_back_to_rapid() (+8 more)

### Community 19 - "web"
Cohesion: 0.08
Nodes (25): build, env_file, restart, volumes, VITE_AUTH0_AUDIENCE, VITE_AUTH0_CLIENT_ID, VITE_AUTH0_DOMAIN, args (+17 more)

### Community 20 - "json"
Cohesion: 0.17
Nodes (18): main(), test_bom_inputs(), test_csv_error_isolated(), test_dotdot_id_sanitised(), test_jsonl_and_unsafe_id(), test_l1_txt_and_csv(), test_l3_empty_input_exit_0(), test_long_id_then_valid_row() (+10 more)

### Community 21 - "upload_tread"
Cohesion: 0.15
Nodes (5): coin_measurer(), default_orientation(), tread_measurer(), TreadOut, upload_tread()

### Community 22 - "damages.py"
Cohesion: 0.13
Nodes (12): Damage, add_damage(), damage_photo(), _DamageFields, DamageIn, DamagePatch, delete_damage(), get_damage() (+4 more)

### Community 23 - "read_sidewall.py"
Cohesion: 0.16
Nodes (12): VisionProvider, OcrBlock, OcrToken, OcrEngine, _dot_matches(), _failed(), _fallback(), _mean() (+4 more)

### Community 24 - "MobileApp.tsx"
Cohesion: 0.14
Nodes (15): LIGHT_ES, useInspection(), Guide(), InspectionHub(), tyreState(), DamageRoute(), HubRoute(), MobileApp() (+7 more)

### Community 26 - "test_tread.py"
Cohesion: 0.22
Nodes (18): _env(), _partial(), _post(), spy(), install(), test_borrowed_zone_stored_and_caps_light(), test_coin_photo_updates_only_its_zone(), test_default_orientation_from_position() (+10 more)

### Community 27 - "Rodi Vision"
Cohesion: 0.09
Nodes (20): CLI de puntuación, Configuración, Cómo se usa, Ejecutarlo, Inicio de sesión del personal con Auth0 (opcional), Instalación, Rodi Vision, Servicios y flujo de datos (+12 more)

### Community 28 - "get_provider"
Cohesion: 0.13
Nodes (15): ExternalAIDisabled, get_provider(), NoneProvider, Settings, S(), test_damage_call_labels_each_frame_and_waits_longer(), generate_content(), test_damage_request_schema_requires_box_and_frame() (+7 more)

### Community 29 - "VisionProvider"
Cohesion: 0.16
Nodes (9): _make_client(), _retryable(), _transport_errors(), DamageAI, DamageDetectionAI, DamageDetectionRequest, DamageRequest, SidewallAI (+1 more)

### Community 30 - "decode_dot"
Cohesion: 0.20
Nodes (14): DotInfo, _build(), _check(), decode_dot(), _groups(), test_3423(), test_commercial_size_not_legacy_dot(), test_invalid_week_or_future() (+6 more)

### Community 32 - "DamageStep.tsx"
Cohesion: 0.16
Nodes (15): Frame, Vocab, clock(), Highlight, FrameTagger(), PhotoInput(), AI_PENDING, Chips() (+7 more)

### Community 33 - "TyreStep.tsx"
Cohesion: 0.21
Nodes (12): Position, Tyre, Zone3, POSITION_ES, ZONE3_ES, ZONES3, CaptureGuide(), STEPS (+4 more)

### Community 34 - "test_auth.py"
Cohesion: 0.20
Nodes (10): h(), test_customer_report_and_media_stay_public(), test_dashboard_needs_the_manager_permission(), test_inspection_records_who_did_it(), test_name_falls_back_to_email(), test_rejection_reason_is_logged_without_the_token(), test_valid_token_passes(), test_wrong_claims_are_401() (+2 more)

### Community 35 - "main"
Cohesion: 0.25
Nodes (13): _fmt(), _load_preds(), main(), _raw_for(), summarise(), _gauge(), _pred(), test_eval_l3_fit_excludes_borrowed_but_mae_includes_them() (+5 more)

### Community 36 - "DamageStep.test.tsx"
Cohesion: 0.25
Nodes (10): Dashboard, DATA, VOCAB, Handler, inspection(), mockFetch(), tyre(), react-router-dom (+2 more)

### Community 37 - "test_video_api.py"
Cohesion: 0.19
Nodes (17): one_damage(), red_ring(), test_bad_point_rejected(), test_concurrent_uploads_do_not_share_a_temp_file(), both(), test_damage_tagged_on_a_frame(), test_frame_from_another_inspection_rejected(), test_new_video_replaces_frames_and_old_ai_suggestions() (+9 more)

### Community 38 - "test_video.py"
Cohesion: 0.16
Nodes (17): extract_keyframes(), Keyframe, det(), FakeProvider, kf(), LabelProvider, make_video(), test_ai_disabled_and_errors_are_warnings_not_crashes() (+9 more)

### Community 39 - "io.py"
Cohesion: 0.21
Nodes (9): coin_zone(), _is_image(), _iter_file(), iter_l1_inputs(), iter_l2_inputs(), iter_l3_inputs(), _warn(), _zone_prefix() (+1 more)

### Community 40 - "auth.tsx"
Cohesion: 0.22
Nodes (13): api, hasToken(), setTokenGetter(), AUTH_CONFIG, AuthConfig, AuthGate(), Gate(), IntakeLink() (+5 more)

### Community 41 - "main.tsx"
Cohesion: 0.22
Nodes (9): DeviceRouter(), DeviceEnv, deviceEnv(), isView(), resolveView(), View, VIEW_KEY, DashboardApp (+1 more)

### Community 42 - "Rodi Vision — Instrucciones para agente de programación (Gemini API)"
Cohesion: 0.12
Nodes (15): API/backend, Arquitectura / límites, Despliegue, Entregables, Funcionalidad A: extracción de datos de neumático, Funcionalidad B: análisis de daños, Funcionalidad C: texto de informe, Objetivo (+7 more)

### Community 43 - "preprocess_variants"
Cohesion: 0.31
Nodes (5): _bgr(), preprocess_variants(), texture_map(), test_preprocess_variants(), test_texture_variant_turns_smooth_raised_letters_dark()

### Community 44 - "DashboardApp.tsx"
Cohesion: 0.29
Nodes (10): mm(), CarDiagram(), TrafficLight(), DashboardApp(), DashboardView(), Kpi(), time(), usePolledDashboard() (+2 more)

### Community 45 - "calibrate.py"
Cohesion: 0.13
Nodes (14): _fit_affine(), fit_calibration(), _fit_offset(), load_calibration(), _loo_mae(), _validate(), test_fit_affine_with_8_or_more_points(), test_fit_all_gauge_equal_is_offset_only() (+6 more)

### Community 46 - "test_cli_l3.py"
Cohesion: 0.24
Nodes (11): _no_env_calib(), _run(), scene_png(), test_cli_l3_bad_calib_exits_1(), test_cli_l3_calib_file(), test_cli_l3_calib_from_settings_env(), test_cli_l3_folders_single_files_and_corrupt(), test_cli_l3_groups_by_prefix() (+3 more)

### Community 47 - "dashboard.py"
Cohesion: 0.32
Nodes (6): Dashboard, dashboard(), InspectionRow, Kpis, Lead, _utc_bounds()

### Community 48 - "compilerOptions"
Cohesion: 0.15
Nodes (12): compilerOptions, isolatedModules, jsx, lib, module, moduleResolution, noEmit, skipLibCheck (+4 more)

### Community 49 - "_Vote"
Cohesion: 0.28
Nodes (3): _best(), _fold_partial_sizes(), _Vote

### Community 51 - "test_reports.py"
Cohesion: 0.27
Nodes (8): _add(), test_add_manual_damage_is_confirmed(), test_damage_photo_and_media(), test_patch_and_delete_damage(), test_report_endpoint_html(), test_report_shows_damage_photo(), test_unknown_type_422(), test_unknown_zone_422()

### Community 52 - "test_cli_l3_coin.py"
Cohesion: 0.29
Nodes (8): _no_env_calib(), _run(), test_coin_zone_names(), test_folder_with_zone_names(), test_method_coin_with_numbered_shots_maps_inner_centre_outer(), test_method_coin_with_too_many_unnamed_shots_fails_cleanly(), test_zone_named_files_are_measured_with_the_coin(), _write()

### Community 53 - "parse_sidewall_text"
Cohesion: 0.25
Nodes (10): extract_flags(), parse_sidewall_text(), test_decode_with_noise_groups(), test_full_ok(), test_garbage_failed(), test_invalid_dot_not_counted(), test_run_flat_flag_and_dot_only(), test_serialises_alias() (+2 more)

### Community 54 - "quality.py"
Cohesion: 0.40
Nodes (5): marker_edge_sigma_px(), _marker_quads(), mm_per_px(), _projected_markers(), CardPose

### Community 55 - "LiveCamera.tsx"
Cohesion: 0.47
Nodes (7): BAND, GUIDE_FRAC, guideCrop(), sidewallCrop(), Caps, LiveCamera(), capture()

### Community 56 - "CLAUDE.md"
Cohesion: 0.22
Nodes (7): Deliverables, Domain rules, Grading constraints that drive the design, Product decisions, Project status, Repo layout, The challenge

### Community 57 - "MockProvider"
Cohesion: 0.29
Nodes (5): _load(), MockProvider, test_mock_custom_values(), test_packaged_mock_defaults_load_via_importlib_resources(), test_fallback_to_provider_only_when_nothing_plausible()

### Community 59 - "eval_l5.py"
Cohesion: 0.23
Nodes (6): _build_parser(), _iso_date(), main(), score_video(), test_one_detection_can_cover_several_truth_rows_of_the_same_zone(), test_recall_and_precision_by_zone()

### Community 62 - "test_dashboard.py"
Cohesion: 0.60
Nodes (3): _seed(), test_dashboard_other_day_is_empty(), test_dashboard_today()

### Community 63 - "rodi-core"
Cohesion: 0.83
Nodes (4): rodi-api, rodi-core, rodi-score, rodi-vision

### Community 78 - "auth.py"
Cohesion: 0.20
Nodes (6): current_user(), _describe(), jwks_client(), require_dashboard(), _unauthorized(), User

### Community 79 - "create_app"
Cohesion: 0.18
Nodes (10): ensure_columns(), make_engine(), create_app(), lifespan(), ApiSettings, settings(), FakeJWKS, secured() (+2 more)

### Community 80 - "upload_sidewall"
Cohesion: 0.18
Nodes (7): apply_l1(), get_tyre(), put_tyre(), save_images(), TyrePut, upload_sidewall(), to_bgr()

### Community 81 - "app/schemas.py"
Cohesion: 0.28
Nodes (8): Tyre, DamageOut, dumps(), inspection_out(), InspectionOut, tyre_out(), tyre_state(), TyreOut

### Community 83 - "api/tests/conftest.py"
Cohesion: 0.29
Nodes (5): client(), heic_bytes(), insp(), jpeg_bytes(), jpeg_with_exif_4000px()

### Community 84 - "test_uploads.py"
Cohesion: 0.43
Nodes (6): _post(), test_decompression_bomb_rejected(), test_upload_accepts_heic(), test_upload_rejects_non_image(), test_upload_rejects_too_big(), test_upload_strips_exif()

## Knowledge Gaps
- **26 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `traffic_light()` connect `measure.py` to `builder.py`, `test_measure.py`, `Rodi Vision`?**
  _High betweenness centrality (0.023) - this node is a cross-community bridge._
- **Are the 12 inferred relationships involving `Calibration` (e.g. with `apply_calibration()` and `_validate()`) actually correct?**
  _`Calibration` has 12 INFERRED edges - model-reasoned connections that need verification._
- **Should `builder.py` be split into smaller, more focused modules?**
  _Cohesion score 0.05750350631136045 - nodes in this community are weakly interconnected._
- **Why does `Nivel 3: profundidad del dibujo (perfil lateral + tarjeta ArUco)` connect `Rodi Vision` to `measure.py`?**
  _High betweenness centrality (0.018) - this node is a cross-community bridge._
- **Are the 32 inferred relationships involving `Envelope` (e.g. with `coin_measurer()` and `reasons_es()`) actually correct?**
  _`Envelope` has 32 INFERRED edges - model-reasoned connections that need verification._
- **Should `render_scene` be split into smaller, more focused modules?**
  _Cohesion score 0.08013937282229965 - nodes in this community are weakly interconnected._
- **Why does `SizeInfo` connect `SizeInfo` to `builder.py`, `v1.py`, `_Vote`, `test_inspections.py`, `read_sidewall.py`?**
  _High betweenness centrality (0.016) - this node is a cross-community bridge._
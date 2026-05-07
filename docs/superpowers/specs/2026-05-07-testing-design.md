# Testing Plan: Close Coverage Gaps

**Date:** 2026-05-07  
**Scope:** Add unit tests for `generate_image.py`, `generate_i2i.py`, and `model_state.py`  
**Approach:** Option 2 — mirror `test_generate_video.py` pattern + URL fallback branches  

## Background

The project has 68 passing tests covering `api_error`, `check_models`, `config`, `generate_video`, `output`, `prompts`, and `settings`. Three non-UI modules have no test coverage:

| Module | Lines | Gap |
|---|---|---|
| `generate_image.py` | 111 | All functions untested |
| `generate_i2i.py` | 103 | All functions untested |
| `model_state.py` | 46 | All functions untested |

UI layers (`app.py`, `tabs/`, `ui_widgets.py`, `dialogs.py`) are excluded — Tkinter is hard to unit test and out of scope.

## Test Files to Add

### `tests/test_generate_image.py` — 11 tests

**`submit_task`**
- Happy path: mock `requests.post`, assert `task_id` returned
- With `negative_prompt`: assert payload includes `"negative_prompt"` key
- HTTP error: `raise_for_status` raises, propagates up
- `ConnectionError`: raises `RuntimeError` with connection message

**`poll_result`**
- Success via `resources[].url`: returns that URL
- Success via fallback `result["url"]`: when `resources` is empty
- Success via fallback `result["images"]`: when both above absent
- `status == "failed"`: raises `RuntimeError`
- Timeout: raises `TimeoutError`
- `cancel_event` set: raises `InterruptedError`

**`generate_image`**
- Patches `submit_task` and `poll_result`, asserts wired correctly

### `tests/test_generate_i2i.py` — 17 tests

**`_encode_image`**
- JPEG file → `data:image/jpeg;base64,...`
- PNG file → `data:image/png;base64,...`

**`_build_i2i_payload`**
- `minimax` provider → `subject_reference_images` is a list
- `bytedance` provider → `image` is a list
- Other provider → `image` is a scalar
- With `negative_prompt` → key present in payload
- Without `negative_prompt` → key absent

**`submit_i2i_task`**
- Happy path: mock `requests.post`, assert `task_id` returned
- HTTP error: propagates
- `ConnectionError`: raises `RuntimeError`

**`poll_i2i_result`**
- Success via `resources[].url`
- Success via fallback `result["url"]`
- Success via fallback `result["images"]`
- `status == "failed"` → `RuntimeError`
- Timeout → `TimeoutError`
- `cancel_event` set → `InterruptedError`

**`generate_i2i`**
- Patches `submit_i2i_task` and `poll_i2i_result`, asserts wired correctly

### `tests/test_model_state.py` — 8 tests

**Fixture: `isolated_model_dicts`**  
Saves copies of all four global dicts before each test and restores after. Handles the module-level `load_user_models()` side effect. Monkeypatches `model_state.USER_MODELS_FILE` and `model_state.MODEL_LOG_FILE` to `tmp_path`.

**`load_user_models`**
- File missing → dicts unchanged
- Valid JSON with all four keys → each dict updated
- Corrupt JSON → silently ignored, dicts unchanged

**`save_user_models`**
- Saves all four dicts with correct JSON keys
- Round-trip: save then load gives back same data

**`append_log`**
- Creates file and writes lines with `[YYYY-MM-DD HH:MM:SS]` prefix
- Appends to existing file (does not overwrite)
- Empty list → nothing written

## Conventions

- All tests follow existing style: `unittest.mock.patch`, `MagicMock`, `tmp_path` fixture
- `time.sleep` is always patched in poll tests to keep suite fast
- No new dependencies required
- All 36 new tests should pass in under 0.1s

## Success Criteria

`pytest` reports 104 passed (68 existing + 36 new), 0 failed, in under 0.3s.

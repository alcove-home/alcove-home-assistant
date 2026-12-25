# ESPHome patch for ESP32-P4 v3 chips

`mipi_dsi` is ESPHome 2026.9.0's component with one line changed in `mipi_dsi.cpp`. ESPHome passes `MIPI_DSI_PHY_CLK_SRC_DEFAULT`, which ESP-IDF 5.5.5 defines as the legacy clock source, and that aborts on chips from v3. Passing 0 lets ESP-IDF pick the right source.

Only the v3 Portrait build uses this copy. `tests/test_portrait_v3.py` fails when the installed ESPHome stops matching it, so recheck the upstream code when upgrading ESPHome and delete this copy once ESPHome fixes it.

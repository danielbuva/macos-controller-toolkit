# Physical controller acceptance

**Full gameplay acceptance runs on the unified release during this audit: 0.** On 1 December 2026 the macOS HID inventory on the inspection host showed neither target product. No fresh hands-on gameplay or before-and-after gameplay video was recorded. The following records separate prior observations from the work required to certify a toolkit release.

Both devices use vendor ID `2DC8`. Pro 3 uses product ID `6009`. Ultimate 2 Wireless uses `6012`. Record the actual transport and mode on each run. A USB or receiver connection, another model with a similar name, or Steam's virtual Xbox identity requires separate evidence.

## Test matrix

Every open cell is pending on a release candidate with the matching game build. Only run the install portion where the toolkit marks the selected version installable. For a diagnostic-only game, record the status and keep its installation and gameplay checks open.

| Game | Pro 3 | Ultimate 2 Wireless | Paired local test | Checks specific to the game |
| --- | --- | --- | --- | --- |
| Hacktag | Open | Open | Open | Select P1/P2, press Start then R1 separately, test all four minigame directions and menu navigation, verify each stick's direction, and check the two players' inputs remain separate. |
| Assault Android Cactus | Open | Open | Open | Compare Advance, Cancel, Toggle and Retry to each saved model map. Check movement, aim, both Fire inputs, both Swap inputs, Start, Select and both Revive inputs in a situation where revive is available. |
| Cuphead | Open | Open | Open | Confirm the bottom and right face buttons follow the configured game prompts. Test the four D-pad directions, single-player movement, jumping, firing, pause and P2 join. Verify independent movement and reconnect ownership. Check any legacy profile an adapter changes with the corresponding physical device before claiming it is preserved. |
| Streets of Rogue | Open | Open | Open | Test the cold-start menu, entering and returning from character select, tutorial movement, aim, pause and shop scrolling. Compare the Interact prompt to the physical button. Operate both players simultaneously, then reconnect them in reverse order. |
| Cult of the Lamb | Open | Open | Open | For a separately validated build, test solo/tutorial allocation, co-op join, attack/dodge, independent simultaneous movement, focus changes, disconnect and reconnect while playing. Record duplicate endpoints or an unexpected second player controlling the Lamb. |

## Earlier evidence

- **Hacktag, Pro 3.** A physical capture recorded 16 ordered controls inside Unity 2018.4.30f1. Start was zero-based index 11 and R1 was index 7. A second run established horizontal D-pad axis 5 and vertical axis 6 with the individual poles recorded. The runtime configuration includes the Ultimate 2 and the latest historical commit swaps its X and Y mappings. The retained captures cover the Pro 3 control readings. [Button capture](evidence/pro3-unity-buttons-20260827.json) · [D-pad capture](evidence/pro3-unity-dpad-axes-20260827.json)
- **Streets of Rogue.** The historical user-test report explicitly records the Pro 3 working at device choice, main menus, tutorial, pause and a shop. That report describes the Unity fallback configuration. Later documentation records distinct native/Apple endpoints and player assignments for both models, plus a cold-start menu quirk. The report of the earlier tutorial run cannot certify the final pair on the current release.
- **Cactus.** The original README records the observed control-number legend and different face-button orders for the two devices. It gives instructions for testing menu movement, aiming, fire/swap, revive and reconnect. No dated per-device completed gameplay checklist was present in the reviewed directory.
- **Cuphead and Cult.** Build reports describe generated files and both models. Cuphead documents Unity axis numbers and the P2 join flow. Cult includes runtime checks for enumeration and solo assignment. A passing build, process survival, or two saved controller IDs cannot establish which character moved in response to simultaneous physical inputs.

## Run procedure

1. Record the release version/commit, game app/build IDs, adapter/config revision, macOS and CPU, controller model, VID/PID, firmware if known, connection mode, player order and per-game Steam Input setting. Use a disposable local save or training area. Record unknown values as unknown.
2. On the original game, reproduce the symptom. Write the physical control, expected action and observed action. Capture a short clip only when it can be recorded without revealing account details. Avoid changing Steam or system-wide settings between observations unless the change is recorded.
3. Quit the game. Open the diagnostic view and deliberately press one control at a time. Exercise both stick extremes and center, triggers, every D-pad direction, four face buttons, bumpers, Start/Select and stick clicks. Record a physical button that produces multiple logical inputs or no input.
4. Run preflight, review the exact files and settings, apply, and verify. Launch normally. Repeat the same scene and control sequence. Check keyboard/mouse input and at least one unaffected action. For two-player use, hold opposite stick directions on both controllers at once and press a button on each in turn.
5. Disconnect and reconnect during a suitable scene, resume after a focus change, and cold-launch once. Record device order, player ownership, soft locks, game warnings and prompt inaccuracies.
6. Quit, restore, verify, and compare every restored target hash with the original preflight. Launch the restored game and repeat the original symptom check. Confirm the save still loads.
7. File one result per game, build and controller arrangement. Mark each exercised control **pass**, **fail**, **unavailable** or **untested**. Record tester/date, attach the toolkit report after inspecting it, and link any consented footage. Redact names, filesystem paths, serial numbers, account IDs and save data.

A failure belongs in the result, including the control and exact scene that exhibited it. Keep previous acceptance records attached to the build they exercised when a game or adapter changes.

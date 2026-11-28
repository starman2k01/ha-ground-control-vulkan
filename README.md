# Ground Control (Vulkan) for Home Assistant, unofficial

A Home Assistant app (add-on) repository that runs [Kiosk Satellite Ground Control](https://github.com/jxlarrea/kiosk-satellite-ground-control) on an **AMD GPU through Vulkan**.

Ground Control's own Home Assistant app runs on the CPU only. Its AMD GPU build is a Docker image (`:vulkan`), and Home Assistant OS has no Docker to run it in. This repository wraps that same upstream image as a Home Assistant app and passes the GPU in (`/dev/dri/renderD128`).

This is not an official project and is not affiliated with Ground Control's author. It contains no Ground Control code, models or text: only a small app definition that points at the upstream image on `ghcr.io`. Ground Control is licensed by its author (CC BY-NC-ND 4.0), so use it under that license. An official Vulkan variant of the app has been requested in [issue 29](https://github.com/jxlarrea/kiosk-satellite-ground-control/issues/29); if upstream adds one, switch to it.

## Install

1. In Home Assistant go to **Settings > Apps > App store**, open the menu, choose **Repositories** and add `https://github.com/starman2k01/ha-ground-control-vulkan`.
2. Install **Kiosk Satellite Ground Control (Vulkan)**, stop the stock Ground Control app (both use port 10900) and start this one.
3. Open **Ground Control (Vulkan)** in the sidebar. The log names the GPU it found.

Needs Home Assistant OS or Supervised on amd64 with an AMD GPU that shows up as `/dev/dri/renderD128`. Check the app's log: it should say `Vulkan on AMD Radeon ...`.

To keep your people, voices and settings from the stock app, copy the contents of its folder `addon_configs/<id>_kiosk_satellite_ground_control` into the new app's folder in `addon_configs` while both apps are stopped.

## How it keeps up with upstream

A GitHub Actions workflow runs every 6 hours (`.github/workflows/update.yml`):

1. It finds the newest upstream version tag.
2. It checks that upstream has published the matching `<version>-vulkan` image. If not, it tries again at the next run.
3. It changes the `version` line in `ground_control_vulkan/config.yaml` and commits.

Home Assistant reads this repository, sees the new version and offers it as an update. The app's version is the image tag, which is why the line has to change for every release.

The script also compares upstream's option names with this app's and prints a warning in the workflow run and the commit message when they differ. It does not copy upstream's files.

## Limits

- One GPU model tested (Radeon 680M). The render node name may differ on other machines; edit `devices` in `config.yaml` if so.
- GitHub pauses scheduled workflows in a repository with no activity for 60 days. The workflow's own commits count as activity, so this only matters if upstream stops releasing.
- Updates are not reviewed. Back up before updating if that matters to you.

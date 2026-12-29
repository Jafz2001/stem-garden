"""The models that audio-separator does not have: where they come from and how they are prepared."""

from collections.abc import Callable
from pathlib import Path

HUB = "https://huggingface.co"
_ANVUEW = f"{HUB}/anvuew/BS-RoFormer/resolve/24988f47270cb3529b62c4f3bbb8234f4586de9b"
_CHOIR = f"{HUB}/rbustos89/scnetmskedchoir/resolve/684c8d2a1fc8348988424e5be9d2892139b9a656"
_MEGA = "https://github.com/ZFTurbo/Music-Source-Separation-Training/releases/download/v1.0.21/mvsep_mega_model_bs_roformer_53_stems"

FILES = {  # name: (address, SHA-256)
    "bs_roformer_ft1_anvuew_sdr_12.55.ckpt": (f"{_ANVUEW}/bs_roformer_ft1_anvuew_sdr_12.55.ckpt",
                                              "60347271e8493fdff28ef558c3b2297afb869a1f4462594ed548038264bec395"),
    "bs_roformer_ft1_anvuew_sdr_12.55.yaml": (f"{_ANVUEW}/config.yaml",
                                              "033e57abee226a480ef410e0631b9fe00e8b7bc9a3bb5fe55659d0b43a238701"),
    "scnet_choir.ckpt": (f"{_CHOIR}/model_scnet_masked_ep_14_sdr_6.9052.ckpt",
                         "1f4982b7e6facf41a81fbf00244cd20597fbbe2939b24731fcfe417651b62a5c"),
    "scnet_choir.yaml": (f"{_CHOIR}/config_choirsep_scnet_small.yaml",
                         "4a6cca8c421d945a2d8115d76c491add9de24189ebaade644c5982591abceaad"),
    "mega_53.ckpt": (f"{_MEGA}_v1.ckpt", "c62820893bbf86d4e734f966bd142d9157cfc8bb8e79e9d8f9ea553f3ff3519f"),
    "mega_53.yaml": (f"{_MEGA}.yaml", "7e198062a251587088adb91215a4f44ab59e67bd62fcc805cf54d6e7dfc51103"),
}
# The 53-instrument model needs 16 GB of graphics memory whole. Each of these keeps only a few instruments, and fits in 3.
CUTS = {
    "bs_roformer_mega_guitars.ckpt": ["electric-guitar", "acoustic-guitar"],
    "bs_roformer_mega_sounds.ckpt": ["synth", "organ", "bowed_strings", "wind"],
    "bs_roformer_mega_percussion.ckpt": ["percussion"],
}


def settings(model: str) -> str:
    return str(Path(model).with_suffix(".yaml"))


def read_settings(file: Path) -> dict:
    import yaml
    return yaml.load(file.read_text(encoding="utf-8"), Loader=yaml.FullLoader)  # they hold Python tuples


def prepare(model: str, folder: Path, download: Callable[[str], None]) -> bool:
    """Leaves the model and its settings in the folder. False if it is not one of ours."""
    if model in FILES:
        download(model)
        download(settings(model))
    elif model in CUTS:
        if not all((folder / settings(cut)).exists() for cut in CUTS):
            download("mega_53.ckpt")
            download("mega_53.yaml")
            _cut(folder)
    else:
        return False
    return True


def _cut(folder: Path) -> None:
    """Shares out the 53-instrument model: all its cuts have the common trunk and the masks of their instruments."""
    import torch
    import yaml
    whole = torch.load(folder / "mega_53.ckpt", map_location="cpu", weights_only=True)
    names = read_settings(folder / "mega_53.yaml")["training"]["instruments"]
    trunk = {key: value for key, value in whole.items() if not key.startswith("mask_estimators.")}
    for model, instruments in CUTS.items():
        weights = dict(trunk)
        for new, instrument in enumerate(instruments):
            old = f"mask_estimators.{names.index(instrument)}."
            weights |= {key.replace(old, f"mask_estimators.{new}."): value for key, value in whole.items() if key.startswith(old)}
        alone = len(instruments) == 1
        options = read_settings(folder / "mega_53.yaml")
        options["model"]["num_stems"] = len(instruments)
        options["training"] |= {"instruments": [*instruments, "other"] if alone else instruments,
                                "target_instrument": instruments[0] if alone else None}
        torch.save(weights, folder / model)
        (folder / settings(model)).write_text(yaml.dump(options), encoding="utf-8")  # last: it marks the cut as finished
    for name in ("mega_53.ckpt", "mega_53.yaml"):
        (folder / name).unlink()


def split_choir(model: Path, source: Path, folder: Path, report: Callable[[float], None]) -> dict[str, Path]:
    """Splits with SCNet, which audio-separator does not have: chunks of two seconds, joined with smooth overlaps."""
    import torch

    from stem_garden import audio
    from stem_garden.scnet.scnet_masked import SCNet
    options = read_settings(model.with_suffix(".yaml"))
    device = "cuda" if torch.cuda.is_available() else "cpu"
    network = SCNet(**options["model"])
    network.load_state_dict(torch.load(model, map_location="cpu", weights_only=True))
    network.to(device).eval()
    size = options["audio"]["chunk_size"]
    window = torch.hann_window(size, device=device) + 1e-4
    sound = torch.from_numpy(audio.read(source).T.copy())
    padded = torch.nn.functional.pad(sound, (size, 2 * size))
    names = options["model"]["sources"]
    result, weight = torch.zeros(len(names), *padded.shape), torch.zeros(padded.shape[-1])
    starts = range(0, padded.shape[-1] - size, size // 4)
    with torch.inference_mode():
        for i, start in enumerate(starts, 1):
            part = slice(start, start + size)
            result[..., part] += (network(padded[None, :, part].to(device))[0] * window).cpu()
            weight[part] += window.cpu()
            report(i / len(starts))
    result = (result / weight.clamp(min=1e-6))[..., size:size + sound.shape[-1]]
    files = {name: folder / f"{name}.wav" for name in names}
    for name, voice in zip(names, result, strict=True):
        audio.write(files[name], voice.numpy().T)
    return files

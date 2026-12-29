"""The models that audio-separator does not have: where they come from and how they are prepared."""

from collections.abc import Callable, Iterable
from pathlib import Path

_HUB = "https://huggingface.co"
_ANVUEW = f"{_HUB}/anvuew/BS-RoFormer/resolve/24988f47270cb3529b62c4f3bbb8234f4586de9b"
_CHOIR = f"{_HUB}/rbustos89/scnetmskedchoir/resolve/684c8d2a1fc8348988424e5be9d2892139b9a656"
_GILLIAAN = f"{_HUB}/gilliaan/Stem-Separation-Models/resolve/62fe7d8e363e7285d1d24aaaab87351ebc566bae"
_STRINGS = f"{_GILLIAAN}/BowedStrings/BandSplitRoformer"
_KIT = f"{_HUB}/bitnimble/stem_separation/resolve/5b9ca857a4da576df5a75b651bc10b418904a511"  # a mirror: the author's link is gone
_FISSION = f"{_HUB}/facebook/stem-fission/resolve/ae009a93ae9a4eeecc05568b55ce9f13056ca335/stem-fission-v1-Large"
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
    "bs_roformer_strings_gilliaan_v2.ckpt": (f"{_STRINGS}/gilliaan_bsroformer_bowedstrings_v2.ckpt",
                                             "e49feede4125404930ea4dd2cd634b8a5850cc9e24dc0565a01ccac466a5bbff"),
    "bs_roformer_strings_gilliaan_v2.yaml": (f"{_STRINGS}/gilliaan_bsroformer_bowedstrings_v2.yaml",
                                             "f32c4491984d6d3656cb078626758bef30ed0367e0d19c50d96392812a6eca74"),
    "MDX23C-DrumSep-5-jarredou.ckpt": (f"{_KIT}/drumsep_5stems_mdx23c_jarredou.ckpt",
                                       "1f8e636fb674b88a52c8399fde9a4ebe2b72b065ca07eed4e03ab1c9f0bfb2e0"),
    "MDX23C-DrumSep-5-jarredou.yaml": (f"{_KIT}/config_drumsep_5stems_mdx23c.yaml",
                                       "d2962f43d6682e8ea84e77fb50a2680e4641ba1749ee95f8ea6e96bba3278944"),
    "fission_encoder.pt": (f"{_FISSION}-encoder-8045edcd.pt", "8045edcdb23bb2c459b9a8ffc6d4654a3938d0bc255d7e64f1b551ba56318269"),
    "fission_vocals.pt": (f"{_FISSION}-vocals-9b7b98a7.pt", "9b7b98a72ad7f755ece33f4487fbeaedb1675a5706ea5548097a0d4332ce6331"),
    "fission_drums.pt": (f"{_FISSION}-drums-d6cba0a7.pt", "d6cba0a7d0a549e09a0ade99a0e9678b76b4d3e05b6840b868324fe23a35fac2"),
    "fission_bass.pt": (f"{_FISSION}-bass-ebeedc44.pt", "ebeedc44bbda1b64a4640c20b218326ae4bb34ce2ac99e070b604f1d72b54f5d"),
    "mega_53.ckpt": (f"{_MEGA}_v1.ckpt", "c62820893bbf86d4e734f966bd142d9157cfc8bb8e79e9d8f9ea553f3ff3519f"),
    "mega_53.yaml": (f"{_MEGA}.yaml", "7e198062a251587088adb91215a4f44ab59e67bd62fcc805cf54d6e7dfc51103"),
}
SIZES = {  # megabytes to download
    "bs_roformer_ft1_anvuew_sdr_12.55.ckpt": 204, "bs_roformer_karaoke_anvuew.ckpt": 204, "scnet_choir.ckpt": 43,
    "BS-Roformer-SW.ckpt": 699, "mega_53.ckpt": 1368, "MDX23C-DrumSep-aufr33-jarredou.ckpt": 438,
    "MDX23C-DrumSep-5-jarredou.ckpt": 438, "bs_roformer_strings_gilliaan_v2.ckpt": 303,
}
FISSION = {  # Stem Fission has a separator per stem; `fission_encoder.pt` serves them all
    "stem-fission-vocals": {"vocals": "fission_vocals.pt"},
    "stem-fission-beat": {"drums": "fission_drums.pt", "bass": "fission_bass.pt"},
}
# The 53-instrument model needs 16 GB of graphics memory whole. Each of these keeps only a few instruments, and fits in 2.
CUTS = {
    "bs_roformer_mega_guitars.ckpt": ["electric-guitar", "acoustic-guitar"],
    "bs_roformer_mega_sounds.ckpt": ["synth", "organ", "bowed_strings", "wind"],
    "bs_roformer_mega_percussion.ckpt": ["percussion"],
    "bs_roformer_mega_congas.ckpt": ["congas", "tambourine", "bells", "triangle", "wind-chimes"],
}


def settings(model: str) -> str:
    return str(Path(model).with_suffix(".yaml"))


def read_settings(file: Path) -> dict:
    import yaml
    return yaml.load(file.read_text(encoding="utf-8"), Loader=yaml.FullLoader)  # they hold Python tuples


def _has_cuts(folder: Path) -> bool:
    return all((folder / settings(cut)).exists() for cut in CUTS)


def missing(wanted: Iterable[str], folder: Path) -> dict[str, int]:
    """Megabytes to download for each model that is not in the folder. The first cut brings all the others."""
    sizes, cuts_ready = {}, _has_cuts(folder)
    for model in wanted:
        if model not in CUTS:
            if not (folder / model).exists():
                sizes[model] = SIZES[model]
        elif not cuts_ready:
            sizes[model], cuts_ready = SIZES["mega_53.ckpt"], True
    return sizes


def prepare(model: str, folder: Path, download: Callable[[str], None]) -> bool:
    """Leaves the model and its settings in the folder. False if it is not one of ours."""
    if model in FILES:
        download(model)
        download(settings(model))
    elif model in CUTS:
        if not _has_cuts(folder):
            download("mega_53.ckpt")
            download("mega_53.yaml")
            _cut(folder)
    elif model in FISSION:
        for name in ("fission_encoder.pt", *FISSION[model].values()):
            download(name)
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

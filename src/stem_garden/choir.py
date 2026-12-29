"""Splits a choir into its voices with SCNet, a network that audio-separator does not have."""
from collections.abc import Callable
from pathlib import Path

from stem_garden import audio
from stem_garden.models import read_settings


def split(model: Path, source: Path, folder: Path, report: Callable[[float], None]) -> dict[str, Path]:
    """Goes in short chunks, joined with smooth overlaps."""
    import torch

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

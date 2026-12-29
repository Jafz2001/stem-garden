"""Splits with Stem Fission, the network behind the best quality: slower than the others, and audio-separator does not have it."""
from collections.abc import Callable
from pathlib import Path

from stem_garden import audio

CHUNK = 8 * audio.SAMPLE_RATE  # what the network was trained with
HOP = CHUNK // 2
FADE = CHUNK // 10
SLICE = 64  # sequences at once: the result is the same as with all of them, in a third of the memory


def split(encoder: Path, separators: dict[str, Path], source: Path, folder: Path,
          report: Callable[[float], None]) -> dict[str, Path]:
    """`separators` holds the weights for each stem. All of them listen through the same encoder."""
    import torch

    from stem_garden.fission.encoder import AudioEncoder, EncoderConfig
    from stem_garden.fission.separator import Separator, SeparatorConfig
    listen = _load(AudioEncoder(EncoderConfig(dim=1280, depth=32)), encoder)
    options = SeparatorConfig(stems=1, dim=512, heads=8, bands=256, spectral_dim=192, spectral_heads=8, feature_layers=33,
                              refinement_passes=3)
    networks = [_in_slices(_load(Separator(options), weights)) for weights in separators.values()]

    def separate(chunk):
        chunk = chunk[None].to(next(listen.parameters()).device)
        heard = listen(chunk)
        return torch.cat([network(chunk, heard)[0] for network in networks]).cpu()

    with torch.inference_mode():
        stems = in_chunks(separate, torch.from_numpy(audio.read(source).T.copy()), report)
    files = {stem: folder / f"{stem}.wav" for stem in separators}
    for file, sound in zip(files.values(), stems, strict=True):
        audio.write(file, sound.numpy().T)
    return files


def _load(network, weights: Path):
    import torch
    device, kind = ("cuda", torch.bfloat16) if torch.cuda.is_available() else ("cpu", torch.float32)
    network.load_state_dict(torch.load(weights, map_location="cpu", weights_only=True, mmap=True))
    return network.to(device, kind).eval()


def _in_slices(network):
    """Its layers take many sequences that do not depend on each other: goes through them a few at a time."""
    import torch

    from stem_garden.fission.separator import SpectralAttention, TransformerBlock

    def sliced(forward, axis):
        return lambda x, *rest: torch.cat([forward(part, *rest) for part in x.split(SLICE, axis)], axis)
    for layer in network.modules():
        if isinstance(layer, TransformerBlock):
            layer.forward = sliced(layer.forward, 0)
        elif isinstance(layer, SpectralAttention):
            layer.forward = sliced(layer.forward, 1)
    return network


def in_chunks(separate: Callable, sound, report: Callable[[float], None]):
    """Joins with short fades what `separate` makes of each chunk. Every moment is heard in two of them."""
    import torch
    from torch.nn.functional import pad
    samples = sound.shape[-1]
    edge = HOP if samples > HOP else 0  # the song goes on in a mirror, so that its ends are heard with something around
    starts = range(0, edge + samples, HOP)
    sound = pad(sound, (edge, edge), mode="reflect")
    sound = pad(sound, (0, starts[-1] + CHUNK - sound.shape[-1]))
    rise = (torch.arange(CHUNK) + 1).div(FADE).clamp(max=1)
    window = rise * rise.flip(0)
    result, weight = 0, torch.zeros(sound.shape[-1])
    for i, start in enumerate(starts, 1):
        stems = separate(sound[:, start:start + CHUNK]) * window
        if i == 1:
            result = torch.zeros(len(stems), *sound.shape)
        result[..., start:start + CHUNK] += stems
        weight[start:start + CHUNK] += window
        report(i / len(starts))
    return (result / weight)[..., edge:edge + samples]

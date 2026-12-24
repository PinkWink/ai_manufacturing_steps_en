"""Part 8: what the notebooks and the factory share when they look at pictures of painted panels.

    labels, pictures = load("data/images/paint")      # the table of labels, and the pictures as one array
    x = prepare(pictures)                             # ready for a network: light taken out, one channel
    model = paint_cnn()                               # the network of episode 35
"""
from pathlib import Path

import numpy as np

KINDS = ("good", "sag", "pinhole")
CNN_FILE = "data/paint_cnn.pt"


def load(folder):
    """labels.csv as a DataFrame, and the pictures in gray: an array (count, 256, 256) with values from 0 to 1."""
    import pandas as pd
    from PIL import Image
    folder = Path(folder)
    labels = pd.read_csv(folder / "labels.csv")
    pictures = np.stack([np.asarray(Image.open(folder / name).convert("L")) for name in labels["file"]])
    return labels, pictures.astype(np.float32) / 255


def prepare(pictures):
    """Take the light out, as in episode 33: divide each picture by the brightness in its middle.
    Returns a tensor (count, 1, 256, 256); good paint is near 0, darker is negative."""
    import torch
    pictures = np.asarray(pictures, dtype=np.float32)
    middle = np.median(pictures[:, 100:156, 100:156], axis=(1, 2))[:, None, None]      # on the panel, also when it swings
    return torch.from_numpy((pictures / middle - 1.0) * 4.0)[:, None]


def paint_cnn():
    """Three blocks of convolution, then one more convolution, the strongest answer of each filter, and three scores."""
    from torch import nn

    def block(inputs, filters):
        return [nn.Conv2d(inputs, filters, kernel_size=3, padding=1),      # filters that slide over the picture
                nn.BatchNorm2d(filters),                                   # keeps the numbers in a good range
                nn.ReLU(),
                nn.MaxPool2d(2)]                                           # half the size: keep the strongest of 2 x 2

    return nn.Sequential(*block(1, 16), *block(16, 32), *block(32, 64),    # 256 -> 128 -> 64 -> 32 pixels
                         nn.Conv2d(64, 64, kernel_size=3, padding=1), nn.ReLU(),
                         nn.AdaptiveMaxPool2d(1), nn.Flatten(),            # for each filter: its strongest answer, anywhere
                         nn.Linear(64, len(KINDS)))                        # three scores: good, sag, pinhole


AUTOENCODER_FILE = "data/paint_autoencoder.pt"


def paint_autoencoder():
    """Episode 36: squeeze a picture to an eighth of its width with 8 numbers per place, and build it up again."""
    from torch import nn
    return nn.Sequential(
        nn.Conv2d(1, 32, kernel_size=3, stride=2, padding=1), nn.ReLU(),              # the encoder: 256 -> 128
        nn.Conv2d(32, 32, kernel_size=3, stride=2, padding=1), nn.ReLU(),             # -> 64
        nn.Conv2d(32, 32, kernel_size=3, stride=2, padding=1), nn.ReLU(),             # -> 32
        nn.Conv2d(32, 8, kernel_size=3, padding=1),                                   # the code: 8 numbers for 8 x 8 pixels
        nn.Conv2d(8, 32, kernel_size=3, padding=1), nn.ReLU(),                        # the decoder
        nn.ConvTranspose2d(32, 32, kernel_size=4, stride=2, padding=1), nn.ReLU(),    # 32 -> 64
        nn.ConvTranspose2d(32, 32, kernel_size=4, stride=2, padding=1), nn.ReLU(),    # -> 128
        nn.ConvTranspose2d(32, 1, kernel_size=4, stride=2, padding=1))                # -> 256


def panel_mask(x, margin=17):
    """Where is the panel? True for the pixels of prepared pictures x that lie on the panel, `margin` pixels away
    from its edge. Found from the picture itself, so it follows a panel that swings."""
    import torch.nn.functional as F

    def shrink(mask, by):                                     # outside the picture counts as not panel
        return -F.max_pool2d(F.pad(-mask, (by, by, by, by), value=0.0), 2 * by + 1, stride=1)

    def grow(mask, by):
        return F.max_pool2d(mask, 2 * by + 1, stride=1, padding=by)

    mask = ((x > -0.7) & (x < 0.3)).float()                   # about as bright as the middle of the picture
    mask = shrink(grow(mask, 3), 3)                           # close small holes: a pinhole is still panel
    mask = grow(shrink(mask, 14), 14)                         # drop everything narrower than a panel
    return shrink(mask, margin)[:, 0] > 0.5

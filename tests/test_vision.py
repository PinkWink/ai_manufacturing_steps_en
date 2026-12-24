import numpy as np
import torch

from ml import vision


def test_prepare_takes_the_light_out():
    rng = np.random.default_rng(0)
    panel = 0.6 + 0.01 * rng.standard_normal((2, 256, 256)).astype(np.float32)
    dim, bright = vision.prepare(panel * 0.7), vision.prepare(panel * 1.3)
    assert dim.shape == (2, 1, 256, 256) and torch.allclose(dim, bright, atol=1e-4)      # the lamp does not matter
    assert abs(float(dim.mean())) < 0.05                                                   # good paint is near 0


def test_cnn_gives_three_scores_and_ignores_position():
    torch.manual_seed(0)
    model = vision.paint_cnn().eval()
    picture = torch.zeros(1, 1, 256, 256)
    picture[0, 0, 96:104, 64:72] = -1.0                                                    # a dark mark
    moved = torch.roll(picture, (40, 80), (2, 3))                                          # the same mark elsewhere, by a multiple of 8
    with torch.no_grad():
        a, b = model(picture), model(moved)
    assert a.shape == (1, len(vision.KINDS)) and torch.allclose(a, b, atol=1e-4)

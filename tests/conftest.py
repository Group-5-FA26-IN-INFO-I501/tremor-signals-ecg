"""Test settings shared by every test file.

Cap OpenMP threads before scikit-learn loads. On the JupyterHub, Python sees every core of the
host machine while each user gets only a few, so HistGradientBoosting starts dozens of threads
that fight over those few cores and a test that takes seconds runs for many minutes. An
OMP_NUM_THREADS you set yourself still wins.
"""
import os

os.environ.setdefault("OMP_NUM_THREADS", "2")

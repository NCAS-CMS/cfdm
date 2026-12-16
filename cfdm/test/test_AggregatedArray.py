import datetime
import faulthandler
import unittest

import numpy as np

faulthandler.enable()  # to debug seg faults and timeouts

import cfdm


class RemoteFile:
    """A file-like stand-in for a remote aggregation file."""

    def __init__(self, url):
        self.url = url


class AggregatedArrayTest(unittest.TestCase):
    """Unit tests for `cfdm.data.AggregatedArray`."""

    def test_AggregatedArray_to_dask_array_file_object(self):
        """Test to_dask_array with a file-object aggregation file."""
        url = "https://example.com/path/to/aggregation.nca"
        fragment_array = {
            "map": np.ma.array([3]),
            "uris": np.array(["file:///not/a/real/fragment.nc"]),
            "identifiers": np.array(["tas"]),
        }
        a = cfdm.data.AggregatedArray(
            filename=RemoteFile(url),
            address="tas",
            dtype=np.dtype("f4"),
            fragment_array=fragment_array,
        )
        self.assertEqual(a.get_fragment_type(), "uri")
        self.assertNotIsInstance(a.get_filename(), str)
        self.assertEqual(a.get_filename(to_string=True), url)

        # Only builds the graph; the fragment is never read
        dx = a.to_dask_array()
        self.assertEqual(dx.shape, (3,))


if __name__ == "__main__":
    print("Run date:", datetime.datetime.now())
    cfdm.environment()
    print()
    unittest.main(verbosity=2)

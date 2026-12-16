import datetime
import faulthandler
import unittest

import numpy as np

faulthandler.enable()  # to debug seg faults and timeouts

import xarray as xr
import zarr

import cfdm


class xarrayTest(unittest.TestCase):
    """Unit test for converting to xarray."""

    def setUp(self):
        """Preparations called immediately before each test method."""
        # Disable log messages to silence expected warnings
        cfdm.log_level("DISABLE")
        # Note: to enable all messages for given methods, lines or
        # calls (those without a 'verbose' option to do the same)
        # e.g. to debug them, wrap them (for methods, start-to-end
        # internally) as follows:
        #
        # cfdm.LOG_LEVEL('DEBUG')
        # < ... test code ... >
        # cfdm.log_level('DISABLE')

    def test_Field_to_xarray(self):
        """Test Field.to_xarray."""
        fields = cfdm.example_fields()

        # Write each field to a different xarray dataset
        for f in fields:
            ds = cfdm.to_xarray(f)
            self.assertIsInstance(ds, xr.Dataset)
            self.assertIn("Conventions", ds.attrs)
            str(ds)

        # Write all fields to one xarray dataset
        ds = cfdm.to_xarray(fields)
        self.assertIsInstance(ds, xr.Dataset)
        str(ds)

    def test_Field_to_xarray_from_disk(self):
        """Test Field.to_xarray on datasets read from disk."""
        # Note: Can't test subsampled_1.nc because this file can't
        #       (yet) be written to disk, and so can't be written to
        #       an in-memory xarray object.
        for dataset in (
            "example_field_0.nc",
            "example_field_0.zarr2",
            "example_field_0.zarr3",
            "gathered.nc",
            "DSG_timeSeries_contiguous.nc",
            "DSG_timeSeries_indexed.nc",
            "DSG_timeSeriesProfile_indexed_contiguous.nc",
            "parent.nc",
            "external.nc",
            "external_missing.nc",
            "combined.nc",
            "geometry_1.nc",
            "geometry_2.nc",
            "geometry_3.nc",
            "geometry_4.nc",
            "geometry_interior_ring.nc",
            "geometry_interior_ring_2.nc",
            "string_char.nc",
            "subsampled_2.nc",
            "ugrid_1.nc",
            "ugrid_2.nc",
            "ugrid_3.nc",
            "test_file.nc",
        ):
            f = cfdm.read(dataset)
            ds = cfdm.to_xarray(f)
            self.assertIsInstance(ds, xr.Dataset)
            str(ds)

    def test_Field_to_xarray_strings(self):
        """Test the string encoding and round trip of station names."""
        f = cfdm.read("DSG_timeSeries_contiguous.nc")[0]
        c = f.auxiliary_coordinate("cf_role=timeseries_id")

        ds = cfdm.to_xarray(f)
        self.assertEqual(ds["station_name"].dims, ("station",))
        self.assertEqual(ds["station_name"].dtype, c.dtype)
        g = cfdm.from_xarray(ds)[0]
        self.assertTrue(f.equals(g))

        ds = cfdm.to_xarray(f, string=False)
        self.assertEqual(ds["station_name"].dims, ("station", "strlen8"))
        self.assertEqual(ds["station_name"].dtype, "S1")

    def test_to_xarray_one_character_strings(self):
        """Preserve one-character strings in native and character arrays."""
        for dtype in ("S1", "U1"):
            with self.subTest(dtype=dtype):
                values = np.array(["A", "B"], dtype=dtype)
                f = cfdm.Field()
                axis = f.set_construct(cfdm.DomainAxis(size=2))
                f.set_data(cfdm.Data([1, 2]), axes=[axis])
                labels = cfdm.AuxiliaryCoordinate(
                    properties={"long_name": "label"},
                    data=cfdm.Data(values),
                )
                f.set_construct(labels, axes=[axis])

                ds = cfdm.to_xarray(f)
                self.assertEqual(ds["auxiliary"].dims, ("dim",))
                self.assertEqual(ds["auxiliary"].dtype, dtype)
                g = cfdm.from_xarray(ds)[0]
                self.assertTrue(f.equals(g))

                ds = cfdm.to_xarray(f, string=False)
                self.assertEqual(ds["auxiliary"].dims, ("dim", "strlen1"))
                g = cfdm.from_xarray(ds)[0]
                self.assertEqual(
                    g.auxiliary_coordinate("long_name=label").array.tolist(),
                    ["A", "B"],
                )

    def test_from_xarray_one_byte_strings(self):
        """Do not concatenate native or already-decoded byte strings."""
        values = np.array([b"A", b"B"], dtype="S1")
        native = xr.Dataset({"labels": ("station", values)})
        chars = xr.Dataset({"labels": (("station", "width"), values[:, None])})
        chars["labels"].encoding["dtype"] = np.dtype("S1")

        store = zarr.storage.MemoryStore()
        native.to_zarr(store, mode="w", zarr_format=2)
        with xr.open_zarr(store, decode_cf=False) as stored:
            for ds in (native, xr.decode_cf(chars), stored):
                (f,) = cfdm.from_xarray(ds)
                self.assertEqual(f.shape, (2,))
                self.assertEqual(f.dtype, values.dtype)
                np.testing.assert_array_equal(f.array, values)

    def test_Field_to_xarray_groups(self):
        """Test Field.to_xarray with groups."""
        f = cfdm.example_field(0)
        g = f.copy()

        ds = cfdm.to_xarray(f)
        self.assertIsInstance(ds, xr.Dataset)

        f.nc_set_variable("/forecast/model/q2")
        ds = cfdm.to_xarray(f)
        self.assertIsInstance(ds, xr.DataTree)
        self.assertIn("q2", ds["/forecast/model"])
        str(ds)

        # group=True
        ds = cfdm.to_xarray([f, g])
        self.assertIsInstance(ds, xr.DataTree)
        str(ds)

        self.assertIn("q", ds)
        self.assertIn("q2", ds["/forecast/model"])

        # group=False
        ds = cfdm.to_xarray(f, group=False)
        self.assertIsInstance(ds, xr.Dataset)
        self.assertIn("q2", ds)
        str(ds)

        ds = cfdm.to_xarray([f, g], group=False)
        self.assertIsInstance(ds, xr.Dataset)
        str(ds)

        self.assertIn("q", ds)
        self.assertIn("q2", ds)

    def test_write_xarray_external(self):
        """Test cfdm.write with xarray and external file."""
        f = cfdm.example_field(0)
        with self.assertRaises(ValueError):
            cfdm.write(f, fmt="XARRAY", external="file.nc")

    def test_from_xarray(self):
        """Test cfdm.from_xarray."""
        # These fields round trip OK!
        f = cfdm.example_fields(0, 2, 5, 7, 12, 13)
        ds = cfdm.to_xarray(f)
        g = cfdm.from_xarray(ds)
        self.assertEqual(len(f), len(g))

        f = sorted(f, key=lambda x: x.get_property("standard_name"))
        g = sorted(g, key=lambda x: x.get_property("standard_name"))
        self.assertEqual(
            [field1.equals(field0) for field0, field1 in zip(f, g)],
            [True] * len(f),
        )

    def test_from_xarray_characters(self):
        """Decode character arrays split along the string-length axis."""
        f = cfdm.read("DSG_timeSeries_contiguous.nc")[0]
        ds = cfdm.to_xarray(f, string=False)
        ds = ds.chunk({"station": 2, "strlen8": 4})
        g = cfdm.from_xarray(ds)[0]
        self.assertTrue(f.equals(g))

    def test_from_xarray_masked_characters(self):
        """Preserve missing strings when reading raw character arrays."""
        filename = "string_char.nc"
        with xr.open_dataset(filename, decode_cf=False, chunks={}) as ds:
            g = cfdm.from_xarray(ds[["c_months4m"]])[0]
            self.assertEqual(
                g.array.tolist(), ["January", None, "March", "April"]
            )

    def test_read_xarray_without_caching(self):
        """Do not load array elements even if cache=True is explicit."""
        f = cfdm.read("DSG_timeSeries_contiguous.nc", cache=False)[0]
        self.assertFalse(f.coordinate("latitude").data.get_cached_elements())
        ds = cfdm.to_xarray(f)
        g = cfdm.from_xarray(ds)[0]
        self.assertFalse(g.coordinate("latitude").data.get_cached_elements())
        h = cfdm.read(ds, cache=True)[0]
        self.assertFalse(h.coordinate("latitude").data.get_cached_elements())

    def test_to_xarray_domain(self):
        """Test cfdm.to_xarray with domain."""
        domains = [f.domain for f in cfdm.example_fields()]

        # Write each domain to a different xarray dataset
        for d in domains:
            ds = cfdm.to_xarray(d)
            self.assertIsInstance(ds, xr.Dataset)
            str(ds)

        # Write all domains to one xarray dataset
        ds = cfdm.to_xarray(domains)
        self.assertIsInstance(ds, xr.Dataset)
        str(ds)


if __name__ == "__main__":
    print("Run date:", datetime.datetime.now())
    cfdm.environment()
    print("")
    unittest.main(verbosity=2)

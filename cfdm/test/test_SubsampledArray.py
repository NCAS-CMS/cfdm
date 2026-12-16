import datetime
import faulthandler
import unittest

import numpy as np

faulthandler.enable()  # to debug seg faults and timeouts

import cfdm


class SubsampledArrayTest(unittest.TestCase):
    """Unit test for the SubsampledArray class."""

    tie_point_indices = cfdm.TiePointIndex(data=[0, 4, 7, 8, 11])

    w = cfdm.InterpolationParameter(data=[5, 10, 5])

    coords = cfdm.SubsampledArray(
        interpolation_name="quadratic",
        compressed_array=cfdm.Data([15, 135, 225, 255, 345]),
        shape=(12,),
        tie_point_indices={0: tie_point_indices},
        parameters={"w": w},
        parameter_dimensions={"w": (0,)},
    )

    u_coords = np.array(
        [
            15.0,
            48.75,
            80.0,
            108.75,
            135.0,
            173.88888889,
            203.88888889,
            225.0,
            255.0,
            289.44444444,
            319.44444444,
            345.0,
        ]
    )

    bounds = cfdm.SubsampledArray(
        interpolation_name="quadratic",
        compressed_array=cfdm.Data([0, 150, 240, 240, 360]),
        shape=(12, 2),
        tie_point_indices={0: tie_point_indices},
        parameters={"w": w},
        parameter_dimensions={"w": (0,)},
    )
    u_bounds = np.array(
        [
            [0.0, 33.2],
            [33.2, 64.8],
            [64.8, 94.80000000000001],
            [94.80000000000001, 123.2],
            [123.2, 150.0],
            [150.0, 188.88888888888889],
            [188.88888888888889, 218.88888888888889],
            [218.88888888888889, 240.0],
            [240.0, 273.75],
            [273.75, 305.0],
            [305.0, 333.75],
            [333.75, 360.0],
        ]
    )

    def setUp(self):
        """Preparations called immediately before each test method."""
        # Disable log messages to silence expected warnings
        cfdm.log_level("DISABLE")
        # Note: to enable all messages for given methods, lines or
        # calls (those without a 'verbose' option to do the same)
        # e.g. to debug them, wrap them (for methods, start-to-end
        # internally) as follows:
        # cfdm.log_level('DEBUG')
        # < ... test code ... >
        # cfdm.log_level('DISABLE')

    def test_SubsampledArray__getitem__(self):
        """Test `SubsampledArray.__getitem__`"""
        coords = self.coords[...]
        bounds = self.bounds[...]
        self.assertEqual(coords.shape, self.u_coords.shape)
        self.assertEqual(bounds.shape, self.u_bounds.shape)
        self.assertTrue(np.allclose(coords, self.u_coords))
        self.assertTrue(np.allclose(bounds, self.u_bounds))

    def test_SubsampledArray_to_memory(self):
        """Test `SubsampledArray.to_memory."""
        self.assertIsInstance(self.coords.to_memory(), cfdm.SubsampledArray)

    def test_SubsampledArray_compressed_dimensions(self):
        """Test `SubsampledArray.compressed_dimensions."""
        self.assertEqual(self.coords.compressed_dimensions(), {0: (0,)})

        c = cfdm.SubsampledArray()
        with self.assertRaises(ValueError):
            c.compressed_dimensions()

    def test_SubsampledArray_get_filename(self):
        """Test SubsampledArray.get_filename."""
        x = self.coords
        self.assertIsNone(x.get_filename(default=None))

        with self.assertRaises(AttributeError):
            x.get_filename()

    def test_SubsampledArray_quadratic_latitude_longitude(self):
        """Test `quadratic_latitude_longitude` interpolation."""
        lat_a, lat_b = 10.0, 30.0
        lon_a, lon_b = 20.0, 50.0
        ce_val, ca_val = 0.02, -0.01

        def ll2v(lat, lon):
            lat_r, lon_r = np.deg2rad(lat), np.deg2rad(lon)
            return np.array(
                [
                    np.cos(lat_r) * np.cos(lon_r),
                    np.cos(lat_r) * np.sin(lon_r),
                    np.sin(lat_r),
                ]
            )

        va = ll2v(lat_a, lon_a)
        vb = ll2v(lat_b, lon_b)
        vr = 0.5 * (va + vb)
        cr = np.sqrt(1 - ce_val**2 - ca_val**2) - np.sqrt(np.dot(vr, vr))
        cv = cr * vr + ce_val * (va - vb) + ca_val * np.cross(va, vb)

        s = np.linspace(0.0, 1.0, 5)
        vp = va[:, None] + s * ((vb - va)[:, None] + 4 * cv[:, None] * (1 - s))
        exp_lat_3d = np.rad2deg(np.arctan2(vp[2], np.hypot(vp[0], vp[1])))
        exp_lon_3d = np.rad2deg(np.arctan2(vp[1], vp[0]))

        v_mid = 0.5 * (va + vb) + cv
        lat_mid = np.rad2deg(
            np.arctan2(v_mid[2], np.hypot(v_mid[0], v_mid[1]))
        )
        lon_mid = np.rad2deg(np.arctan2(v_mid[1], v_mid[0]))
        cll_lat = lat_mid - 0.5 * (lat_a + lat_b)
        cll_lon = lon_mid - 0.5 * (lon_a + lon_b)
        exp_lat_ll = lat_a + s * (lat_b - lat_a + 4 * cll_lat * (1 - s))
        exp_lon_ll = lon_a + s * (lon_b - lon_a + 4 * cll_lon * (1 - s))

        # 1-D lat-lon interpolation (location_use_3d_cartesian = False)
        tpi = cfdm.TiePointIndex(data=[0, 4])
        ce = cfdm.InterpolationParameter(data=[ce_val])
        ca = cfdm.InterpolationParameter(data=[ca_val])
        flags = cfdm.InterpolationParameter(
            data=[0],
            properties={
                "flag_masks": np.array([1], dtype=np.int8),
                "flag_meanings": "location_use_3d_cartesian",
            },
        )
        params = {"ce": ce, "ca": ca, "interpolation_subarea_flags": flags}
        param_dims = {
            "ce": (0,),
            "ca": (0,),
            "interpolation_subarea_flags": (0,),
        }

        lat_arr = cfdm.SubsampledArray(
            interpolation_name="quadratic_latitude_longitude",
            compressed_array=cfdm.Data([lat_a, lat_b]),
            shape=(5,),
            tie_point_indices={0: tpi},
            parameters=params,
            parameter_dimensions=param_dims,
            dependent_tie_points={"longitude": cfdm.Data([lon_a, lon_b])},
            dependent_tie_point_dimensions={"longitude": (0,)},
        )
        lon_arr = cfdm.SubsampledArray(
            interpolation_name="quadratic_latitude_longitude",
            compressed_array=cfdm.Data([lon_a, lon_b]),
            shape=(5,),
            tie_point_indices={0: tpi},
            parameters=params,
            parameter_dimensions=param_dims,
            dependent_tie_points={"latitude": cfdm.Data([lat_a, lat_b])},
            dependent_tie_point_dimensions={"latitude": (0,)},
        )

        self.assertTrue(np.allclose(lat_arr[...], exp_lat_ll))
        self.assertTrue(np.allclose(lon_arr[...], exp_lon_ll))

        # 2-D mixed lat-lon and 3-D cartesian along non-subsampled axis
        ce_2d = cfdm.InterpolationParameter(data=[[ce_val], [ce_val]])
        ca_2d = cfdm.InterpolationParameter(data=[[ca_val], [ca_val]])
        flags_2d = cfdm.InterpolationParameter(
            data=[[0], [1]],
            properties={
                "flag_masks": np.array([1], dtype=np.int8),
                "flag_meanings": "location_use_3d_cartesian",
            },
        )
        params_2d = {
            "ce": ce_2d,
            "ca": ca_2d,
            "interpolation_subarea_flags": flags_2d,
        }
        param_dims_2d = {
            "ce": (0, 1),
            "ca": (0, 1),
            "interpolation_subarea_flags": (0, 1),
        }
        lat_2d = cfdm.SubsampledArray(
            interpolation_name="quadratic_latitude_longitude",
            compressed_array=cfdm.Data([[lat_a, lat_b], [lat_a, lat_b]]),
            shape=(2, 5),
            tie_point_indices={1: tpi},
            parameters=params_2d,
            parameter_dimensions=param_dims_2d,
            dependent_tie_points={
                "longitude": cfdm.Data([[lon_a, lon_b], [lon_a, lon_b]])
            },
            dependent_tie_point_dimensions={"longitude": (0, 1)},
        )
        lon_2d = cfdm.SubsampledArray(
            interpolation_name="quadratic_latitude_longitude",
            compressed_array=cfdm.Data([[lon_a, lon_b], [lon_a, lon_b]]),
            shape=(2, 5),
            tie_point_indices={1: tpi},
            parameters=params_2d,
            parameter_dimensions=param_dims_2d,
            dependent_tie_points={
                "latitude": cfdm.Data([[lat_a, lat_b], [lat_a, lat_b]])
            },
            dependent_tie_point_dimensions={"latitude": (0, 1)},
        )
        res_lat_2d = lat_2d[...]
        res_lon_2d = lon_2d[...]
        self.assertTrue(np.allclose(res_lat_2d[0], exp_lat_ll))
        self.assertTrue(np.allclose(res_lat_2d[1], exp_lat_3d))
        self.assertTrue(np.allclose(res_lon_2d[0], exp_lon_ll))
        self.assertTrue(np.allclose(res_lon_2d[1], exp_lon_3d))


if __name__ == "__main__":
    print("Run date:", datetime.datetime.now())
    cfdm.environment()
    print("")
    unittest.main(verbosity=2)

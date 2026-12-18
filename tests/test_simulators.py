import json
import unittest
from unittest import mock
from mdf import native

U1="0897BFB7-F53A-4B4F-8240-5BCF9D6784DC"
U2="07B7C0CD-587D-469B-BB41-EB95CA7A9BDA"
U3="5620E94C-FD26-4D56-9E08-24FEE9B59BB8"


class Cleanup(unittest.TestCase):
    def test_removes_only_this_runs_simulators(self):
        live={"iOS-27-0":[{"name":"MDF-1568144e205d-iPhone-16-Pro","udid":U1},
                          {"name":"MDF-4511c39838d6-iPhone-16-Pro","udid":U2},
                          {"name":"iPhone 16 Pro","udid":U3}]}
        calls=[]
        def run(argv,**kw):
            calls.append(argv[2:])
            if argv[2]=="delete":
                for group in live.values():
                    group[:]=[d for d in group if d["udid"]!=argv[3]]
            return mock.Mock(stdout=json.dumps({"devices":live}).encode())
        with mock.patch.object(native.subprocess,"run",run):
            removed=native.cleanup("1568144e205d4c0a")
        self.assertEqual(removed,[U1])
        self.assertIn(["shutdown",U1],calls)
        self.assertIn(["delete",U1],calls)
        self.assertFalse(any(U2 in c or U3 in c for c in calls))

    def test_no_simctl(self):
        with mock.patch.object(native.subprocess,"run",side_effect=OSError):
            self.assertEqual(native.cleanup("1568144e205d4c0a"),[])

    def test_rejects_bad_run(self):
        with self.assertRaises(ValueError):
            native.cleanup("")


if __name__=="__main__":
    unittest.main()

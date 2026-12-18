import os
import tempfile
import tomllib
import unittest

from _setup import SCRIPTS  # noqa: F401
from uus_projekt_lib import config

VALID = {
    "projekt": {"nimi": "huxley", "kaust": "/home/u/huxley"},
    "repo": [{"nimi": "huxley", "url": "git@github.com:sviljus/huxley.git", "alamkaust": "huxley", "remote": "origin", "tyyp": "github"}],
    "ligipaas": {
        "github": {
            "tyyp": "github",
            "url": "https://api.github.com",
            "kasutus": "gh api user",
            "token_viide": "fail:~/.minu_teadmised/huxley/tokenid#github",
        }
    },
}


def copy(**changes):
    import copy as _copy
    data = _copy.deepcopy(VALID)
    for dotted, value in changes.items():
        target = data
        parts = dotted.split("__")
        for part in parts[:-1]:
            target = target[int(part)] if isinstance(target, list) else target[part]
        last = parts[-1]
        if isinstance(target, list):
            target[int(last)] = value
        elif value is DELETE:
            del target[last]
        else:
            target[last] = value
    return data


DELETE = object()


class ValidateTest(unittest.TestCase):
    def test_valid_metadata_has_no_errors(self):
        self.assertEqual(config.validate(VALID), [])

    def test_root_must_be_table(self):
        self.assertEqual(len(config.validate([])), 1)

    def test_project_name_rules(self):
        for bad in ("", "Huxley", "-x", "a b", "x" * 64, "a/b", "../x"):
            with self.subTest(bad=bad):
                self.assertTrue(config.validate(copy(projekt__nimi=bad)), bad)
        for name in ("a", "x" * 63):
            data = copy(projekt__nimi=name)
            data["ligipaas"]["github"]["token_viide"] = f"fail:~/.minu_teadmised/{name}/tokenid#github"
            self.assertEqual(config.validate(data), [], name)

    def test_project_table_missing(self):
        data = copy()
        del data["projekt"]
        self.assertTrue(any("projekt" in e for e in config.validate(data)))

    def test_project_folder_must_be_absolute(self):
        self.assertTrue(config.validate(copy(projekt__kaust="relative/path")))

    def test_repo_rules(self):
        self.assertTrue(config.validate(copy(repo__0__alamkaust="../out")))
        self.assertTrue(config.validate(copy(repo__0__alamkaust="/abs")))
        self.assertTrue(config.validate(copy(repo__0__tyyp="bitbucket")))
        self.assertTrue(config.validate(copy(repo__0__url="http://x/y.git")))
        self.assertTrue(config.validate(copy(repo__0__url="ext::sh -c id")))
        self.assertTrue(config.validate(copy(repo__0__url="file:///etc")))
        self.assertTrue(config.validate(copy(repo__0__nimi="")))
        self.assertTrue(config.validate(copy(repo__0="not a table")))
        self.assertTrue(config.validate(copy(repo="nope")))

    def test_repo_is_optional(self):
        data = copy()
        del data["repo"]
        self.assertEqual(config.validate(data), [])

    def test_access_rules(self):
        self.assertTrue(config.validate(copy(ligipaas__github__tyyp="ftp")))
        self.assertTrue(config.validate(copy(ligipaas__github__url="http://api.github.com")))
        self.assertTrue(config.validate(copy(ligipaas__github__url="https://")))
        self.assertTrue(config.validate(copy(ligipaas__github__url=5)))
        self.assertTrue(config.validate(copy(ligipaas__github__kasutus="")))
        self.assertTrue(config.validate(copy(ligipaas__github__token_viide="env:X")))
        self.assertTrue(config.validate(copy(ligipaas__github__token_viide=None)))
        self.assertTrue(config.validate(copy(ligipaas__github="x")))
        self.assertTrue(config.validate(copy(ligipaas="x")))
        self.assertTrue(config.validate({**VALID, "ligipaas": {"bad name": VALID["ligipaas"]["github"]}}))

    def test_access_is_optional(self):
        data = copy()
        del data["ligipaas"]
        self.assertEqual(config.validate(data), [])

    def test_secret_like_keys_are_refused_everywhere(self):
        for key in ("token", "parool", "password", "passwd", "secret", "salasona"):
            with self.subTest(key=key):
                self.assertTrue(config.validate(copy(ligipaas__github__extra=None) | {"ligipaas": {"github": {**VALID["ligipaas"]["github"], key: "x"}}}))
        data = copy()
        data["repo"][0]["token"] = "abc"
        self.assertTrue(any("saladuse" in e for e in config.validate(data)))

    def test_token_viide_key_is_allowed(self):
        self.assertEqual(config.validate(VALID), [])


class HardeningTest(unittest.TestCase):
    def test_userinfo_in_access_url_refused(self):
        for url in ("https://u:ghp_SECRET@github.com", "https://ghp_SECRET@github.com", "https://:pw@github.com"):
            with self.subTest(url=url):
                errors = config.validate(copy(ligipaas__github__url=url))
                self.assertTrue(any("kasutajat" in e for e in errors), errors)

    def test_userinfo_in_https_repo_url_refused(self):
        for url in ("https://x-access-token:ghp_SECRET@github.com/a/b", "https://tok@github.com/a/b"):
            with self.subTest(url=url):
                self.assertTrue(any("kasutajat" in e for e in config.validate(copy(repo__0__url=url))))

    def test_repo_url_allowlist(self):
        good = ("https://github.com/a/b.git", "git@github.com:a/b.git", "ssh://git@host.example/a/b.git",
                "ssh://host.example/a/b", "git@gitlab.sise.envir.ee:grupp/repo.git")
        for url in good:
            with self.subTest(url=url):
                self.assertEqual(config.validate(copy(repo__0__url=url)), [], url)
        bad = ("HTTP://github.com/a/b", "http://github.com/a/b", "git://github.com/a/b", "fd::3", "ext::sh -c id", "file:///etc",
               "/etc/passwd", "--upload-pack=touch /tmp/pwn", "-oProxyCommand=x", "https://", "ssh://", "git@host:-x",
               "git@host:path with space", "https://github.com/a\nb", "ssh://u:pw@host/a", "ftp://h/a", "")
        for url in bad:
            with self.subTest(url=url):
                self.assertTrue(config.validate(copy(repo__0__url=url)), url)

    def test_repo_url_must_be_text(self):
        self.assertTrue(config.validate(copy(repo__0__url=5)))
        self.assertEqual(config.repo_url_problem(None), "puudub või pole tekst")

    def test_unknown_keys_refused_in_every_table(self):
        self.assertTrue(any("tundmatu" in e for e in config.validate(copy(projekt__extra="x"))))
        self.assertTrue(any("tundmatu" in e for e in config.validate(copy(repo__0__extra="x"))))
        self.assertTrue(any("tundmatu" in e for e in config.validate(copy(ligipaas__github__extra="x"))))

    def test_secret_like_key_names_refused(self):
        names = ("api_key", "apikey", "API-KEY", "credential", "credentials", "pat", "auth", "authorization", "bearer",
                 "key", "private_key", "token_viide_x", "mytoken_viide", "token", "Token", "secret_value")
        for name in names:
            with self.subTest(name=name):
                data = copy()
                data["ligipaas"]["github"][name] = "x"
                errors = config.validate(data)
                self.assertTrue(any("saladuse" in e or "tundmatu" in e for e in errors), (name, errors))

    def test_exact_token_viide_key_is_allowed(self):
        self.assertEqual(config.validate(VALID), [])

    def test_token_ref_path_rules(self):
        bad = ("fail:tokenid#github", "fail:../tokenid#github", "fail:/tmp/tokenid#github",
               "fail:~/.minu_teadmised/other/tokenid#github", "fail:~/.minu_teadmised/huxley/other#github",
               "fail:/abs/x/../.minu_teadmised/huxley/tokenid#github", "fail:~/.minu_teadmised/huxley/tokenid",
               "fail:~/.minu_teadmised/huxley/tokenid#bad section", "env:X", "")
        for ref in bad:
            with self.subTest(ref=ref):
                self.assertTrue(config.validate(copy(ligipaas__github__token_viide=ref)), ref)
        for ref in ("fail:~/.minu_teadmised/huxley/tokenid#github",
                    "fail:/home/u/.minu_teadmised/huxley/tokenid#github"):
            with self.subTest(ref=ref):
                self.assertEqual(config.validate(copy(ligipaas__github__token_viide=ref)), [], ref)

    def test_token_file_inside_project_folder_refused(self):
        data = copy(projekt__kaust="/home/u")
        data["ligipaas"]["github"]["token_viide"] = "fail:/home/u/.minu_teadmised/huxley/tokenid#github"
        self.assertTrue(any("projekti kaustas" in e for e in config.validate(data)))
        data["projekt"]["kaust"] = "/home/u/.minu_teadmised/huxley/tokenid"
        self.assertTrue(any("projekti kaustas" in e for e in config.validate(data)))

    def test_root_level_keys_and_tables_are_refused(self):
        for extra in ({"notes": "ghp_SECRETVALUE"}, {"github": {"value": "x"}}, {"x": 1}):
            with self.subTest(extra=extra):
                self.assertTrue(any("tundmatu" in e for e in config.validate({**VALID, **extra})))

    def test_token_shaped_values_refused_anywhere(self):
        shaped = ("ghp_abcdefghijklmnopqrstuvwxyz0123456789", "github_pat_11AAAA_bbbbbbbb", "glpat-abcdefghij12345",
                  "ATATT3xFfGF0abcd", "xoxb-1234-abcd", "AKIAABCDEFGHIJKLMNOP", "gho_abcdef1234")
        for value in shaped:
            with self.subTest(value=value):
                errors = config.validate(copy(ligipaas__github__kasutus=f"kasuta {value}"))
                self.assertTrue(any("näeb välja nagu token" in e for e in errors))
                self.assertFalse(any(value in e for e in errors))

    def test_names_that_merely_contain_a_token_prefix_are_allowed(self):
        for name in ("ghs_tools", "org/ghr_build", "my-ghp_x", "xoxb-1"):
            with self.subTest(name=name):
                self.assertEqual(config.validate(copy(repo__0__nimi=name)), [], name)

    def test_access_names_that_look_like_secrets_are_refused(self):
        data = copy()
        data["ligipaas"] = {"jira-auth": data["ligipaas"].pop("github")}
        data["ligipaas"]["jira-auth"]["token_viide"] = "fail:~/.minu_teadmised/huxley/tokenid#jira"
        self.assertTrue(any("saladuse" in e for e in config.validate(data)))

    def test_created_date_type_and_format(self):
        self.assertEqual(config.validate(copy(projekt__loodud="2026-10-28")), [])
        for bad in ("ghp_x", "28.10.2026", 5, ""):
            with self.subTest(bad=bad):
                self.assertTrue(config.validate(copy(projekt__loodud=bad)))

    def test_hosts_and_users_starting_with_dash_refused(self):
        for url in ("ssh://-oProxyCommand=x@host/a", "ssh://-oProxyCommand=touch%20pwn/a", "https://-evil/x",
                    "-o@host:path", "ok@-host:path"):
            with self.subTest(url=url):
                self.assertTrue(config.validate(copy(repo__0__url=url)), url)
        self.assertTrue(config.validate(copy(ligipaas__github__url="https://-evil.example")))

    def test_token_file_inside_folder_detected_case_insensitively_and_through_symlinks(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            real = os.path.join(tmp, "proj")
            os.makedirs(os.path.join(real, ".minu_teadmised", "huxley"))
            link = os.path.join(tmp, "link")
            os.symlink(real, link)
            ref = f"fail:{link}/.minu_teadmised/huxley/tokenid#github"
            data = copy(projekt__kaust=real)
            data["ligipaas"]["github"]["token_viide"] = ref
            self.assertTrue(any("projekti kaustas" in e for e in config.validate(data)))
            upper = f"fail:{real.upper()}/.minu_teadmised/huxley/tokenid#github"
            data["ligipaas"]["github"]["token_viide"] = upper
            self.assertTrue(any("projekti kaustas" in e for e in config.validate(data)))

    def test_token_ref_check_tolerates_missing_project_table(self):
        data = copy()
        del data["projekt"]
        self.assertTrue(config.validate(data))


class LoadTest(unittest.TestCase):
    def test_load_reads_valid_toml(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "m")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(config.dumps(VALID))
            self.assertEqual(config.load(path), VALID)

    def test_load_bad_toml_raises_value_error_without_traceback_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "m")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("[[[")
            with self.assertRaises(ValueError):
                config.load(path)


class DumpsTest(unittest.TestCase):
    def roundtrip(self, data):
        self.assertEqual(tomllib.loads(config.dumps(data)), data)

    def test_roundtrip_schema(self):
        self.roundtrip(VALID)

    def test_roundtrip_special_characters(self):
        self.roundtrip({"a": {"text": 'quote " back \\ nl \n tab \t cr \r ctl \x01 del \x7f õäöü'}})

    def test_roundtrip_types(self):
        self.roundtrip({"t": {"flag": True, "off": False, "n": 7, "list": ["a", "b\"c"], "empty": []}})

    def test_roundtrip_quoted_keys(self):
        self.roundtrip({"odd key": {"x y": "v"}})

    def test_roundtrip_nested_and_multiple_repos(self):
        data = {"projekt": {"nimi": "a", "kaust": "/x"}, "repo": [{"nimi": "r1"}, {"nimi": "r2"}], "ligipaas": {"a": {"x": "1"}, "b": {"x": "2"}}}
        self.roundtrip(data)

    def test_roundtrip_array_of_tables_with_only_subtables(self):
        self.roundtrip({"a": [{"b": {"x": 1}}, {"b": {"x": 2}}]})

    def test_unsupported_value_type_raises(self):
        with self.assertRaises(TypeError):
            config.dumps({"a": {"x": 1.5}})
        with self.assertRaises(TypeError):
            config.dumps({"a": {"x": [1, 2]}})

    def test_output_ends_with_single_newline(self):
        text = config.dumps(VALID)
        self.assertTrue(text.endswith("\n") and not text.endswith("\n\n"))


if __name__ == "__main__":
    unittest.main()

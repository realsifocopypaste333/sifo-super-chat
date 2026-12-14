from unittest.mock import Mock, patch

from django.test import SimpleTestCase

from brain_app import services


class DirectProviderDiscoveryTests(SimpleTestCase):
    def test_youtube_search_uses_yt_dlp_flat_results_without_downloading(self):
        import sys
        from types import SimpleNamespace

        captured = {}

        class FakeYoutubeDL:
            def __init__(self, options):
                captured["options"] = options

            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc_value, traceback):
                return False

            def extract_info(self, query, download=False):
                captured["query"] = query
                captured["download"] = download
                return {
                    "entries": [{
                        "id": "AbCdEf12345",
                        "title": "Ayumi Hamasaki official video",
                        "thumbnail": "https://i.ytimg.com/vi/AbCdEf12345/hqdefault.jpg",
                    }]
                }

        fake_module = SimpleNamespace(YoutubeDL=FakeYoutubeDL)
        with patch.dict(sys.modules, {"yt_dlp": fake_module}):
            results = services._youtube_search_candidates("Ayumi Hamasaki", 4)

        self.assertEqual(captured["query"], "ytsearch4:Ayumi Hamasaki")
        self.assertFalse(captured["download"])
        self.assertTrue(captured["options"]["skip_download"])
        self.assertEqual(
            results[0]["href"],
            "https://www.youtube.com/watch?v=AbCdEf12345",
        )
        self.assertEqual(
            results[0]["thumbnail"],
            "https://i.ytimg.com/vi/AbCdEf12345/hqdefault.jpg",
        )
        self.assertEqual(
            captured["options"]["extractor_args"]["youtube"]["player_client"],
            ["tv", "web_safari", "ios", "android"],
        )
        self.assertIn("node", captured["options"]["js_runtimes"])
        self.assertIn("deno", captured["options"]["js_runtimes"])

    def test_youtube_search_retries_android_and_date_sorted_profiles(self):
        import sys
        from types import SimpleNamespace

        calls = []
        payloads = [
            {"entries": []},
            {"entries": []},
            {"entries": [{
                "id": "AbCdEf12345",
                "title": "Ayumi Hamasaki alternate search result",
            }]},
            {"entries": []},
        ]

        class FakeYoutubeDL:
            def __init__(self, options):
                calls.append({"options": options})

            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc_value, traceback):
                return False

            def extract_info(self, query, download=False):
                calls[-1]["query"] = query
                calls[-1]["download"] = download
                return payloads.pop(0)

        with patch.dict(sys.modules, {
            "yt_dlp": SimpleNamespace(YoutubeDL=FakeYoutubeDL)
        }):
            results = services._youtube_search_candidates("Ayumi Hamasaki", 4)

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["title"], "Ayumi Hamasaki alternate search result")
        self.assertEqual(len(calls), 4)
        self.assertEqual(calls[0]["query"], "ytsearch4:Ayumi Hamasaki")
        self.assertEqual(
            calls[1]["options"]["extractor_args"]["youtube"]["player_client"],
            ["tv"],
        )
        self.assertEqual(calls[2]["query"], "ytsearchdate4:Ayumi Hamasaki")
        self.assertEqual(
            calls[2]["options"]["extractor_args"]["youtube"]["player_client"],
            ["tv", "web_safari", "ios", "android"],
        )
        self.assertEqual(calls[3]["query"], "ytsearchdate4:Ayumi Hamasaki")
        self.assertEqual(calls[3]["options"]["extractor_args"]["youtube"]["player_client"], ["web_safari"])

    def test_invidious_api_search_normalizes_video_ids_to_youtube_watch_urls(self):
        response = Mock()
        response.json.return_value = [{
            "type": "video",
            "videoId": "AbCdEf12345",
            "title": "Ayumi Hamasaki live",
            "description": "Official concert video",
            "videoThumbnails": [{"quality": "maxres", "url": "https://img.example/ayumi.jpg"}],
        }]
        with patch.object(services.requests, "get", return_value=response) as request:
            results = services._invidious_instance_search(
                "https://invidious.example", "Ayumi Hamasaki", 1
            )

        self.assertEqual(len(results), 1)
        self.assertEqual(
            results[0]["href"],
            "https://www.youtube.com/watch?v=AbCdEf12345",
        )
        self.assertTrue(results[0]["_sifo_trusted_youtube_search"])
        self.assertEqual(results[0]["thumbnail"], "https://img.example/ayumi.jpg")
        self.assertEqual(
            request.call_args.args[0],
            "https://invidious.example/api/v1/search",
        )
        self.assertEqual(request.call_args.kwargs["params"]["type"], "video")

    def test_piped_api_search_follows_next_page_and_normalizes_youtube_urls(self):
        first_page = Mock()
        first_page.json.return_value = {
            "items": [{
                "type": "stream",
                "url": "/watch?v=AbCdEf12345",
                "title": "Ayumi Hamasaki first video",
            }],
            "nextpage": "opaque-next-page-token",
        }
        second_page = Mock()
        second_page.json.return_value = {
            "items": [{
                "type": "stream",
                "url": "/watch?v=ZyXwVu98765",
                "title": "Ayumi Hamasaki second video",
            }],
        }
        with patch.object(
            services.requests, "get", side_effect=[first_page, second_page]
        ) as request:
            results = services._piped_instance_search(
                "https://pipedapi.example", "Ayumi Hamasaki", 2
            )

        self.assertEqual(
            [item["href"] for item in results],
            [
                "https://www.youtube.com/watch?v=AbCdEf12345",
                "https://www.youtube.com/watch?v=ZyXwVu98765",
            ],
        )
        self.assertTrue(all(item["_sifo_trusted_youtube_search"] for item in results))
        self.assertEqual(request.call_count, 2)
        self.assertEqual(
            request.call_args_list[1].args[0],
            "https://pipedapi.example/nextpage/search",
        )
        self.assertEqual(
            request.call_args_list[1].kwargs["params"]["nextpage"],
            "opaque-next-page-token",
        )

    def test_bilibili_direct_search_uses_signed_wbi_endpoint_and_thumbnail(self):
        homepage_response = Mock()
        finger_response = Mock()
        finger_response.json.return_value = {
            "data": {"b_3": "test-buvid3", "b_4": "test-buvid4"}
        }
        nav_response = Mock()
        nav_response.json.return_value = {
            "data": {
                "wbi_img": {
                    "img_url": "https://i0.hdslb.com/bfs/wbi/" + ("a" * 32) + ".png",
                    "sub_url": "https://i0.hdslb.com/bfs/wbi/" + ("b" * 32) + ".png",
                }
            }
        }
        result_response = Mock()
        result_response.json.return_value = {
            "code": 0,
            "data": {
                "result": [{
                    "bvid": "BV1xx411c7mD",
                    "title": "<em class='keyword'>Ayumi</em> Hamasaki live",
                    "description": "Concert",
                    "pic": "//i0.hdslb.com/bfs/archive/ayumi.jpg",
                }]
            }
        }
        session = Mock()
        session.headers = {}
        session.cookies = Mock()
        session.get.side_effect = [
            homepage_response, finger_response, nav_response, result_response
        ]
        with patch.object(services.requests, "Session", return_value=session):
            results = services._bilibili_search_candidates("Ayumi Hamasaki", 5)

        self.assertEqual(
            results[0]["href"],
            "https://www.bilibili.com/video/BV1xx411c7mD",
        )
        self.assertEqual(results[0]["title"], "Ayumi Hamasaki live")
        self.assertEqual(
            results[0]["thumbnail"],
            "https://i0.hdslb.com/bfs/archive/ayumi.jpg",
        )
        session.cookies.set.assert_any_call(
            "buvid3", "test-buvid3", domain=".bilibili.com", path="/"
        )
        session.cookies.set.assert_any_call(
            "buvid4", "test-buvid4", domain=".bilibili.com", path="/"
        )
        self.assertEqual(
            session.get.call_args_list[3].args[0],
            "https://api.bilibili.com/x/web-interface/wbi/search/type",
        )
        signed_params = session.get.call_args_list[3].kwargs["params"]
        self.assertEqual(signed_params["search_type"], "video")
        self.assertIn("wts", signed_params)
        self.assertRegex(signed_params["w_rid"], r"^[0-9a-f]{32}$")

    def test_bilibili_wbi_signing_is_deterministic_and_strips_reserved_characters(self):
        import hashlib
        from urllib.parse import urlencode

        img_key = "a" * 32
        sub_key = "b" * 32
        result = services._bilibili_wbi_signed_params(
            {"keyword": "Ayumi!'()", "search_type": "video"},
            img_key,
            sub_key,
            now=1700000000,
        )
        mixin_source = img_key + sub_key
        mixin_key = "".join(
            mixin_source[index]
            for index in services._BILIBILI_WBI_MIXIN_KEY_TABLE
        )[:32]
        canonical = urlencode(sorted({
            "keyword": "Ayumi",
            "search_type": "video",
            "wts": 1700000000,
        }.items()))
        expected = hashlib.md5((canonical + mixin_key).encode("utf-8")).hexdigest()
        self.assertEqual(result["w_rid"], expected)
        self.assertEqual(result["keyword"], "Ayumi")


    def test_odysee_search_parses_claims_but_is_not_a_video_fallback(self):
        response = Mock()
        response.json.return_value = [{
            "name": "artist-live",
            "claimId": "0123456789abcdef0123456789abcdef01234567",
        }]
        with patch.object(services.requests, "get", return_value=response):
            results = services._odysee_search_candidates("Ayumi Hamasaki", 5)

        self.assertEqual(
            results[0]["href"],
            "https://odysee.com/artist-live:0123456789abcdef0123456789abcdef01234567",
        )
        self.assertEqual(results[0]["title"], "artist live")
        self.assertEqual(results[0]["description"], "Ayumi Hamasaki")
        self.assertEqual(
            services._safe_video_embed(results[0]["href"]),
            (
                "Odysee",
                "https://odysee.com/$/embed/artist-live:0123456789abcdef0123456789abcdef01234567",
            ),
        )

        ddgs = Mock()
        ddgs.videos.return_value = []
        ddgs.text.return_value = []
        with patch.object(services, "DDGS", return_value=ddgs), patch.object(
            services, "_youtube_search_candidates", return_value=[]
        ), patch.object(
            services, "_invidious_search_candidates", return_value=[]
        ), patch.object(
            services, "_piped_search_candidates", return_value=[]
        ), patch.object(services, "_odysee_search_candidates") as odysee_search:
            rendered = services.tool_video_search("Ayumi Hamasaki", max_results=4)

        self.assertEqual(rendered, "")
        odysee_search.assert_not_called()

    def test_odysee_direct_search_normalizes_canonical_lbry_url(self):
        response = Mock()
        response.json.return_value = [{
            "title": "Ayumi Hamasaki live",
            "canonical_url": "lbry://@ayumi:abcd/artist-live:0123456789abcdef",
            "thumbnail": "//thumbs.odycdn.com/ayumi.jpg",
        }]
        with patch.object(services.requests, "get", return_value=response) as request:
            results = services._odysee_search_candidates("Ayumi Hamasaki", 5)

        self.assertEqual(
            results[0]["href"],
            "https://odysee.com/@ayumi:abcd/artist-live:0123456789abcdef",
        )
        self.assertEqual(
            results[0]["thumbnail"],
            "https://thumbs.odycdn.com/ayumi.jpg",
        )
        self.assertEqual(
            request.call_args.args[0],
            "https://lighthouse.odysee.tv/search",
        )
        self.assertEqual(request.call_args.kwargs["params"]["mediaType"], "video")


class MediaSearchTests(SimpleTestCase):
    def test_image_search_returns_only_unique_safe_local_markdown_images(self):
        from pathlib import Path
        import tempfile

        index = Mock()
        index.images.return_value = [
            {"title": "Ayumi [live]", "image": "https://images.example/ayumi-1.jpg"},
            {"title": "Duplicate", "image": "https://images.example/ayumi-1.jpg"},
            {"title": "Insecure", "image": "http://images.example/ayumi-2.jpg"},
            {"title": "Bad scheme", "image": "javascript:alert(1)"},
            {"title": "Ayumi portrait", "thumbnail": "https://images.example/ayumi-3.jpg"},
        ]

        def fake_download(url, images_dir, sequence):
            folder = Path(images_dir)
            folder.mkdir(parents=True, exist_ok=True)
            path = folder / f"photo-{sequence:02d}.jpg"
            path.write_bytes(bytes((255, 216, 255)) + b"original-" + str(sequence).encode("ascii"))
            return path, "image/jpeg", path.stat().st_size

        def fake_archive(folder, filenames):
            archive = Path(folder) / "photos.7z"
            archive.write_bytes(b"fake verified archive")
            return archive

        with tempfile.TemporaryDirectory() as temp_dir:
            listing = "\n".join(
                f"Path = images/{name}" for name in ("photo-00001.jpg", "photo-00002.jpg")
            )
            with patch.object(services, "MEDIA_SEARCH_TARGET_IMAGES", 2), \
                 patch.object(services, "MEDIA_SEARCH_MAX_IMAGES", 8), \
                 patch.object(services, "MEDIA_SEARCH_ROOT", Path(temp_dir) / "media_search"), \
                 patch.object(services, "_download_public_media_image", side_effect=fake_download) as download, \
                 patch.object(services, "_create_media_search_archive", side_effect=fake_archive), \
                 patch.object(services.shutil, "which", return_value="/usr/bin/7z"), \
                 patch.object(services.subprocess, "run", return_value=Mock(returncode=0, stdout=listing, stderr="")), \
                 patch.object(services, "DDGS", return_value=index):
                result = services.tool_image_search("  Ayumi   Hamasaki  ", max_results=2)

        asset_id = result.split("/api/media-search/", 1)[1].split("/", 1)[0]
        self.assertEqual(
            result,
            f"![Ayumi live](/api/media-search/{asset_id}/images/photo-00001.jpg/)\n\n"
            f"![Ayumi portrait](/api/media-search/{asset_id}/images/photo-00002.jpg/)\n\n"
            f"[Unduh semua foto · 2 foto (7Z)](/api/media-search/{asset_id}/archive/)",
        )
        self.assertEqual(download.call_count, 2)
        index.images.assert_called_once_with("Ayumi Hamasaki", max_results=400)

    def test_image_search_rejects_empty_and_overlong_queries(self):
        index = Mock()
        with patch.object(services, "DDGS", return_value=index):
            self.assertEqual(services.tool_image_search("  "), "")
            self.assertEqual(services.tool_image_search("x" * 401), "")
        index.images.assert_not_called()

    def test_video_search_returns_50_per_batch_past_1000_youtube_first(self):
        index = Mock()
        index.videos.return_value = []
        index.text.return_value = []
        youtube = [
            {
                "title": f"Ayumi Hamasaki concert {number:04d}",
                "href": f"https://www.youtube.com/watch?v=V{number:010d}",
            }
            for number in range(1050)
        ]
        with patch.object(services, "DDGS", return_value=index), \
             patch.object(services, "_youtube_search_candidates", return_value=youtube) as yt_search, \
             patch.object(services, "_invidious_search_candidates", return_value=[]), \
             patch.object(services, "_piped_search_candidates", return_value=[]), \
             patch.object(services, "_odysee_search_candidates", return_value=[]), \
             patch.object(services, "_bilibili_search_candidates", return_value=[]), \
             patch.object(services, "_peertube_search_candidates", return_value=[]):
            first_page = services.tool_video_search(
                "Ayumi Hamasaki", max_results=50, page=1
            )
            second_page = services.tool_video_search(
                "Ayumi Hamasaki", max_results=50, page=2
            )
            page_twenty = services.tool_video_search(
                "Ayumi Hamasaki", max_results=50, page=20
            )
            page_twenty_one = services.tool_video_search(
                "Ayumi Hamasaki", max_results=50, page=21
            )

        pages = [
            first_page.split("\n\n"),
            second_page.split("\n\n"),
            page_twenty.split("\n\n"),
            page_twenty_one.split("\n\n"),
        ]
        self.assertTrue(all(len(cards) == 50 for cards in pages))
        self.assertTrue(all(
            card.startswith("![video: YouTube |")
            for cards in pages for card in cards
        ))
        self.assertEqual(
            [yt_search.call_args_list[i].args[1] for i in range(4)],
            [50, 100, 1000, 1050],
        )
        self.assertEqual(len(set(card for cards in pages for card in cards)), 200)
        self.assertIn("concert 0999", pages[2][-1])
        self.assertIn("concert 1000", pages[3][0])
        # A full YouTube result window must return without waiting for fallback indexes.
        index.videos.assert_not_called()
        index.text.assert_not_called()

    def test_yt_dlp_merges_date_sorted_results_after_the_first_1000(self):
        import sys
        from types import SimpleNamespace

        calls = []
        relevance_entries = [
            {"id": f"R{number:010d}", "title": f"Relevance {number}"}
            for number in range(1000)
        ]
        date_entries = [
            {"id": f"D{number:010d}", "title": f"Date {number}"}
            for number in range(1000)
        ]

        class FakeYoutubeDL:
            def __init__(self, options):
                self.options = options

            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc_value, traceback):
                return False

            def extract_info(self, query, download=False):
                calls.append((query, download, self.options["playlistend"]))
                entries = date_entries if query.startswith("ytsearchdate") else relevance_entries
                return {"entries": entries}

        with patch.dict(sys.modules, {
            "yt_dlp": SimpleNamespace(YoutubeDL=FakeYoutubeDL)
        }):
            results = services._youtube_search_candidates("Ayumi Hamasaki", 1050)

        self.assertEqual(len(results), 1050)
        self.assertEqual(calls, [
            ("ytsearch1050:Ayumi Hamasaki", False, 1050),
            ("ytsearch1050:Ayumi Hamasaki", False, 1050),
            ("ytsearchdate1050:Ayumi Hamasaki", False, 1050),
        ])
        self.assertEqual(
            results[0]["href"],
            "https://www.youtube.com/watch?v=R0000000000",
        )
        self.assertEqual(
            results[-1]["href"],
            "https://www.youtube.com/watch?v=D0000000049",
        )

    def test_video_search_keeps_only_official_youtube_results(self):
        index = Mock()
        index.videos.return_value = [
            {
                "title": "Ayumi live concert",
                "content": "https://www.youtube.com/watch?v=AbCdEf12345",
            },
            {
                "title": "Ayumi Odysee mirror",
                "content": "https://odysee.com/@ayumi:abcd/artist-live:0123456789abcdef",
            },
            {
                "title": "Untrusted host",
                "content": "https://video.evil.example/watch?v=AbCdEf12345",
            },
        ]
        index.text.return_value = []

        with patch.object(services, "DDGS", return_value=index), patch.object(services, "_youtube_search_candidates", return_value=[]), patch.object(services, "_invidious_search_candidates", return_value=[]), patch.object(services, "_piped_search_candidates", return_value=[]), patch.object(services, "_odysee_search_candidates") as odysee_search, patch.object(services, "_bilibili_search_candidates") as bilibili_search, patch.object(services, "_peertube_search_candidates") as peertube_search:
            result = services.tool_video_search("Ayumi Hamasaki live", max_results=8)

        self.assertEqual(result.count("![video:"), 1)
        self.assertIn("![video: YouTube | Ayumi live concert", result)
        self.assertIn("](https://www.youtube.com/embed/AbCdEf12345)", result)
        self.assertIn("source=https://www.youtube.com/watch?v=AbCdEf12345", result)
        self.assertNotIn("odysee.com", result)
        self.assertNotIn("bilibili.com", result)
        self.assertNotIn("framatube.org", result)
        self.assertNotIn("evil.example", result)
        odysee_search.assert_not_called()
        bilibili_search.assert_not_called()
        peertube_search.assert_not_called()

        text_queries = [call.args[0] for call in index.text.call_args_list]
        self.assertTrue(all("site:youtube.com" in query for query in text_queries))

    def test_audio_search_returns_an_inline_audio_player(self):
        index = Mock()
        index.videos.return_value = [{
            "title": "Ayumi Hamasaki song",
            "content": "https://www.youtube.com/watch?v=AbCdEf12345",
        }]
        index.text.return_value = []
        peer_tube_response = Mock()
        peer_tube_response.json.return_value = {"data": []}
        with patch.object(services, "DDGS", return_value=index), patch.object(
            services, "_youtube_search_candidates", return_value=[]
        ), patch.object(
            services, "_odysee_search_candidates", return_value=[]
        ), patch.object(
            services, "_bilibili_search_candidates", return_value=[]
        ), patch.object(
            services.requests, "get", return_value=peer_tube_response
        ):
            result = services.tool_audio_search("Ayumi Hamasaki", max_results=4)
        self.assertTrue(
            result.startswith("![audio: YouTube | Ayumi Hamasaki song")
        )
        self.assertIn(
            "](https://www.youtube.com/embed/AbCdEf12345)",
            result,
        )
        self.assertIn("poster=https://i.ytimg.com/vi/AbCdEf12345/hqdefault.jpg", result)
        self.assertIn(
            "source=https://www.youtube.com/watch?v=AbCdEf12345",
            result,
        )

    def test_audio_search_keeps_odysee_audio_player(self):
        index = Mock()
        index.videos.return_value = []
        index.text.return_value = []
        odysee_result = [{
            "title": "Ayumi Hamasaki official live song",
            "href": "https://odysee.com/@ayumi:abcd/live-song:0123456789abcdef0123456789abcdef",
        }]

        with patch.object(services, "DDGS", return_value=index), patch.object(
            services, "_youtube_search_candidates", return_value=[]
        ), patch.object(
            services, "_odysee_search_candidates", return_value=odysee_result
        ) as odysee_search, patch.object(
            services, "_bilibili_search_candidates", return_value=[]
        ), patch.object(
            services, "_peertube_search_candidates", return_value=[]
        ):
            result = services.tool_audio_search("Ayumi Hamasaki", max_results=4)

        self.assertIn("![audio: Odysee | Ayumi Hamasaki official live song", result)
        self.assertIn(
            "https://odysee.com/$/embed/@ayumi:abcd/live-song:0123456789abcdef0123456789abcdef",
            result,
        )
        odysee_search.assert_called_once_with("Ayumi Hamasaki", 4, "audio")

    def test_video_embed_rejects_spoofed_hosts_and_non_https_urls(self):
        self.assertIsNone(
            services._safe_video_embed("https://youtube.com.evil.example/watch?v=AbCdEf12345")
        )
        self.assertIsNone(
            services._safe_video_embed("http://www.youtube.com/watch?v=AbCdEf12345")
        )
        self.assertIsNone(
            services._safe_video_embed("https://user:pass@www.youtube.com/watch?v=AbCdEf12345")
        )

    def test_media_tools_are_registered_with_chat_dispatch(self):
        tools = {item["function"]["name"] for item in services.TOOLS}
        self.assertIn("cari_gambar", tools)
        self.assertIn("cari_video", tools)
        self.assertIn("cari_audio", tools)
        self.assertIs(services.TOOL_DISPATCH["cari_gambar"], services.tool_image_search)
        self.assertIs(services.TOOL_DISPATCH["cari_video"], services.tool_video_search)
        self.assertIs(services.TOOL_DISPATCH["cari_audio"], services.tool_audio_search)

    def test_media_search_rejects_private_network_and_local_hosts(self):
        for url in (
            "https://127.0.0.1/image.jpg",
            "https://10.0.0.4/image.jpg",
            "https://localhost/image.jpg",
            "https://camera.local/image.jpg",
            "https://service.internal/image.jpg",
        ):
            with self.subTest(url=url):
                self.assertEqual(services._safe_public_media_url(url), "")

    def test_collaborator_receives_only_matching_media_tools(self):
        from brain_app.debat import _collaborator_tools

        image_names = {
            item["function"]["name"]
            for item in _collaborator_tools("Find Ayumi Hamasaki photos")
        }
        video_names = {
            item["function"]["name"]
            for item in _collaborator_tools("Find Ayumi Hamasaki videos on YouTube and Bilibili")
        }
        self.assertIn("cari_gambar", image_names)
        self.assertNotIn("cari_video", image_names)
        self.assertIn("cari_video", video_names)
        self.assertNotIn("cari_gambar", video_names)
        audio_names = {
            item["function"]["name"]
            for item in _collaborator_tools("Find Ayumi Hamasaki audio")
        }
        self.assertIn("cari_audio", audio_names)

    def test_video_embed_supports_short_youtube_and_bilibili_av_links(self):
        self.assertEqual(
            services._safe_video_embed("https://youtu.be/AbCdEf12345"),
            ("YouTube", "https://www.youtube.com/embed/AbCdEf12345"),
        )
        self.assertEqual(
            services._safe_video_embed("https://www.bilibili.com/video/av123456/"),
            ("Bilibili", "https://player.bilibili.com/player.html?aid=123456"),
        )



class MediaSearchArchiveTests(SimpleTestCase):
    def test_photo_search_downloads_original_bytes_and_builds_verified_7z(self):
        from pathlib import Path
        import tempfile

        index = Mock()
        index.images.return_value = [
            {"title": "Ayumi portrait", "image": "https://images.example/ayumi-1.jpg"},
            {"title": "Duplicate URL", "image": "https://images.example/ayumi-1.jpg"},
            {"title": "Ayumi concert", "image": "https://images.example/ayumi-2.jpg"},
        ]
        jpeg = bytes((255, 216, 255)) + b"original-photo-bytes"

        def fake_download(url, images_dir, sequence):
            folder = Path(images_dir)
            folder.mkdir(parents=True, exist_ok=True)
            path = folder / f"photo-{sequence:02d}.jpg"
            path.write_bytes(jpeg + str(sequence).encode("ascii"))
            return path, "image/jpeg", path.stat().st_size

        def fake_7z(args, **kwargs):
            if len(args) > 1 and args[1] == "a":
                Path(args[5]).write_bytes(b"7z-archive-test")
            listing = "\n".join(f"Path = images/photo-{i:05d}.jpg" for i in (1, 2))
            return Mock(returncode=0, stdout=listing, stderr="")

        with tempfile.TemporaryDirectory() as temp_dir:
            archive_root = Path(temp_dir) / "media_search"
            with patch.object(services, "MEDIA_SEARCH_TARGET_IMAGES", 2), \
                 patch.object(services, "MEDIA_SEARCH_MAX_IMAGES", 8), \
                 patch.object(services, "MEDIA_SEARCH_ROOT", archive_root), \
                 patch.object(services, "_download_public_media_image", side_effect=fake_download) as download, \
                 patch.object(services, "_media_host_is_public", return_value=True), \
                 patch.object(services.shutil, "which", return_value="/usr/bin/7z"), \
                 patch.object(services.subprocess, "run", side_effect=fake_7z) as run_7z, \
                 patch.object(services, "DDGS", return_value=index):
                result = services.tool_image_search("Ayumi Hamasaki", max_results=2)

            self.assertEqual(download.call_count, 2)
            self.assertIn("![Ayumi portrait](/api/media-search/", result)
            self.assertIn("![Ayumi concert](/api/media-search/", result)
            self.assertIn("[Unduh semua foto · 2 foto (7Z)](/api/media-search/", result)
            asset_id = result.split("/api/media-search/", 1)[1].split("/", 1)[0]
            with patch.object(services, "MEDIA_SEARCH_ROOT", archive_root):
                resolved_archive = services.resolve_media_search_archive(asset_id)
                self.assertIsNotNone(resolved_archive)
                self.assertTrue(resolved_archive.is_file())
                first_image = services.resolve_media_search_image(asset_id, "photo-00001.jpg")
                self.assertEqual(first_image[0].read_bytes(), jpeg + b"1")
                self.assertEqual(first_image[1], "image/jpeg")
            self.assertEqual(run_7z.call_count, 3)
            self.assertEqual(run_7z.call_args_list[0].args[0][1:4], ["a", "-t7z", "-mx=1"])

    def test_7z_is_required_and_zip_is_never_created(self):
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as temp_dir:
            with patch.object(services.shutil, "which", return_value=None):
                with self.assertRaises(RuntimeError):
                    services._create_media_search_archive(Path(temp_dir), [])
            self.assertFalse((Path(temp_dir) / "photos.zip").exists())

    def test_image_downloader_rejects_private_dns_before_request(self):
        with patch.object(
            services.socket,
            "getaddrinfo",
            return_value=[
                (services.socket.AF_INET, services.socket.SOCK_STREAM, 6, "", ("192.168.1.20", 443))
            ],
        ), patch.object(services.requests, "get") as request:
            self.assertIsNone(
                services._download_public_media_image(
                    "https://images.example/photo.jpg", "/tmp/sifo-test-images", 1
                )
            )
        request.assert_not_called()

    def test_image_downloader_rejects_non_image_payload(self):
        response = Mock(status_code=200)
        response.headers = {"Content-Type": "text/html", "Content-Length": "20"}
        with patch.object(services, "_media_host_is_public", return_value=True), \
             patch.object(services.requests, "get", return_value=response):
            self.assertIsNone(
                services._download_public_media_image(
                    "https://images.example/photo.jpg", "/tmp/sifo-test-images", 1
                )
            )
        response.close.assert_called_once()

    def test_image_and_archive_paths_require_valid_asset_id_and_name(self):
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            asset_id = "12345678-1234-5678-1234-567812345678"
            folder = root / asset_id
            images = folder / "images"
            images.mkdir(parents=True)
            (images / "photo-00001.jpg").write_bytes(b"\xff\xd8\xfftest")
            (folder / "photos.7z").write_bytes(b"archive")
            with patch.object(services, "MEDIA_SEARCH_ROOT", root):
                self.assertIsNotNone(services.resolve_media_search_image(asset_id, "photo-00001.jpg"))
                (images / "photo-00100.jpg").write_bytes(b"\\xff\\xd8\\xffphoto100")
                self.assertIsNotNone(services.resolve_media_search_image(asset_id, "photo-00100.jpg"))
                self.assertIsNone(services.resolve_media_search_image(asset_id, "../secrets.txt"))
                self.assertIsNotNone(services.resolve_media_search_archive(asset_id))
                self.assertIsNone(services.resolve_media_search_archive("../../etc"))



class DirectMediaIntentTests(SimpleTestCase):
    def test_photo_queries_are_routed_to_direct_search_with_clean_subject(self):
        request = services.detect_direct_media_search_request(
            "Cari foto Ayumi Hamasaki dari semua sumber, tampilkan fotonya saja"
        )
        self.assertEqual(request, {"kind": "image", "query": "Ayumi Hamasaki"})

    def test_common_indonesian_typos_still_route_direct_search_without_ai(self):
        request = services.detect_direct_media_search_request(
            "arai gambara ayumi hamasaki"
        )
        self.assertEqual(
            request,
            {"kind": "image", "query": "ayumi hamasaki"},
        )

    def test_video_queries_are_routed_to_direct_search(self):
        request = services.detect_direct_media_search_request(
            "Find videos of Ayumi Hamasaki live on YouTube and Bilibili"
        )
        self.assertEqual(request, {"kind": "video", "query": "Ayumi Hamasaki live"})

    def test_audio_requests_route_directly_without_ai(self):
        self.assertEqual(
            services.detect_direct_media_search_request("cari lagu ayumi hamasaki"),
            {"kind": "audio", "query": "ayumi hamasaki"},
        )
        self.assertEqual(
            services.detect_direct_media_search_request("listen to Ayumi Hamasaki music"),
            {"kind": "audio", "query": "Ayumi Hamasaki"},
        )

    def test_media_subject_queries_without_action_are_still_direct(self):
        self.assertEqual(
            services.detect_direct_media_search_request("Ayumi Hamasaki photos"),
            {"kind": "image", "query": "Ayumi Hamasaki"},
        )
        self.assertEqual(
            services.detect_direct_media_search_request("foto kucing lucu"),
            {"kind": "image", "query": "kucing lucu"},
        )

    def test_normal_chat_and_image_generation_are_not_misrouted(self):
        self.assertIsNone(services.detect_direct_media_search_request("Who is Ayumi Hamasaki?"))
        self.assertIsNone(services.detect_direct_media_search_request("Siapa Ayumi Hamasaki?"))
        self.assertIsNone(services.detect_direct_media_search_request("Apa lagu paling populer?"))
        self.assertIsNone(services.detect_direct_media_search_request("Please create an image of a cat"))
        self.assertIsNone(services.detect_direct_media_search_request("Explain how image search works"))
        self.assertIsNone(services.detect_direct_media_search_request("cari foto"))



class LargePhotoCollageTests(SimpleTestCase):
    def test_image_search_targets_at_least_201_distinct_web_photos_and_verified_7z(self):
        from pathlib import Path
        import tempfile

        results = [
            {"title": f"Photo {index}", "image": f"https://images.example/photo-{index}.jpg"}
            for index in range(1, 202)
        ]
        index = Mock()
        index.images.return_value = results

        def fake_download(url, images_dir, sequence):
            folder = Path(images_dir)
            folder.mkdir(parents=True, exist_ok=True)
            path = folder / f"photo-{sequence:05d}.jpg"
            path.write_bytes(bytes((255, 216, 255)) + str(sequence).encode("ascii"))
            return path, "image/jpeg", path.stat().st_size

        def fake_archive(folder, filenames):
            archive = Path(folder) / "photos.7z"
            archive.write_bytes(b"verified archive test fixture")
            return archive

        listing = "\n".join(f"Path = images/photo-{i:05d}.jpg" for i in range(1, 202))
        with tempfile.TemporaryDirectory() as temp_dir:
            with patch.object(services, "MEDIA_SEARCH_ROOT", Path(temp_dir) / "media_search"), \
                 patch.object(services, "MEDIA_SEARCH_TARGET_IMAGES", 201), \
                 patch.object(services, "_download_public_media_image", side_effect=fake_download) as download, \
                 patch.object(services, "_create_media_search_archive", side_effect=fake_archive), \
                 patch.object(services.subprocess, "run", return_value=Mock(returncode=0, stdout=listing, stderr="")), \
                 patch.object(services.shutil, "which", return_value="/usr/bin/7z"), \
                 patch.object(services, "DDGS", return_value=index):
                result = services.tool_image_search("Ayumi Hamasaki", max_results=100)

        self.assertEqual(result.count("![Photo"), 201)
        self.assertIn("(7Z)", result)
        self.assertEqual(download.call_count, 201)
        index.images.assert_called_once()

    def test_search_fails_closed_when_less_than_201_photos_download(self):
        from pathlib import Path
        import tempfile

        index = Mock()
        index.images.return_value = [{"title": "Only photo", "image": "https://images.example/photo.jpg"}]
        with tempfile.TemporaryDirectory() as temp_dir:
            with patch.object(services, "MEDIA_SEARCH_ROOT", Path(temp_dir) / "media_search"), \
                 patch.object(services, "MEDIA_SEARCH_TARGET_IMAGES", 201), \
                 patch.object(services, "_download_public_media_image", return_value=None), \
                 patch.object(services, "DDGS", return_value=index):
                with self.assertRaises(RuntimeError):
                    services.tool_image_search("Ayumi Hamasaki")


    def test_youtube_site_search_keeps_valid_results_with_localized_titles(self):
        index = Mock()
        index.videos.return_value = []

        def text_search(query, max_results=10):
            if "site:youtube.com" in query:
                return [{
                    "title": "Video berbahasa lokal",
                    "href": "https://www.youtube.com/watch?v=AbCdEf12345",
                    "body": "Judul tidak mengulang kata pencarian",
                }]
            return []

        index.text.side_effect = text_search
        with patch.object(services, "DDGS", return_value=index), \
             patch.object(services, "_youtube_search_candidates", return_value=[]), \
             patch.object(services, "_invidious_search_candidates", return_value=[]), \
             patch.object(services, "_piped_search_candidates", return_value=[]), \
             patch.object(services, "_odysee_search_candidates", return_value=[]), \
             patch.object(services, "_bilibili_search_candidates", return_value=[]), \
             patch.object(services, "_peertube_search_candidates", return_value=[]):
            result = services.tool_video_search("Ayumi Hamasaki", max_results=8)

        self.assertIn("![video: YouTube | Video berbahasa lokal", result)
        self.assertIn(
            "https://www.youtube.com/embed/AbCdEf12345",
            result,
        )

from unittest.mock import Mock, patch

from django.test import SimpleTestCase

from brain_app import services


class MediaSearchTests(SimpleTestCase):
    def test_image_search_returns_only_unique_safe_markdown_images(self):
        index = Mock()
        index.images.return_value = [
            {"title": "Ayumi [live]", "image": "https://images.example/ayumi-1.jpg"},
            {"title": "Duplicate", "image": "https://images.example/ayumi-1.jpg"},
            {"title": "Insecure", "image": "http://images.example/ayumi-2.jpg"},
            {"title": "Bad scheme", "image": "javascript:alert(1)"},
            {"title": "Ayumi portrait", "thumbnail": "https://images.example/ayumi-3.jpg"},
        ]
        with patch.object(services, "DDGS", return_value=index):
            result = services.tool_image_search("  Ayumi   Hamasaki  ", max_results=8)

        self.assertEqual(
            result,
            "![Ayumi live](https://images.example/ayumi-1.jpg)\n\n"
            "![Ayumi portrait](https://images.example/ayumi-3.jpg)",
        )
        index.images.assert_called_once_with("Ayumi Hamasaki", max_results=8)

    def test_image_search_rejects_empty_and_overlong_queries(self):
        index = Mock()
        with patch.object(services, "DDGS", return_value=index):
            self.assertEqual(services.tool_image_search("  "), "")
            self.assertEqual(services.tool_image_search("x" * 401), "")
        index.images.assert_not_called()

    def test_video_search_returns_allowlisted_youtube_and_bilibili_embeds(self):
        index = Mock()
        index.videos.return_value = [
            {
                "title": "Ayumi live concert",
                "content": "https://www.youtube.com/watch?v=AbCdEf12345",
            },
            {
                "title": "Untrusted host",
                "content": "https://video.evil.example/watch?v=AbCdEf12345",
            },
        ]
        index.text.return_value = [
            {
                "title": "Ayumi Hamasaki Bilibili",
                "href": "https://www.bilibili.com/video/BV1xx411c7mD/",
            }
        ]
        with patch.object(services, "DDGS", return_value=index):
            result = services.tool_video_search("Ayumi Hamasaki live", max_results=8)

        self.assertIn(
            "![video: YouTube | Ayumi live concert]"
            "(https://www.youtube-nocookie.com/embed/AbCdEf12345)",
            result,
        )
        self.assertIn(
            "![video: Bilibili | Ayumi Hamasaki Bilibili]"
            "(https://player.bilibili.com/player.html?bvid=BV1xx411c7mD)",
            result,
        )
        self.assertNotIn("evil.example", result)
        index.videos.assert_called_once_with("Ayumi Hamasaki live", max_results=4)
        index.text.assert_called_once_with(
            "site:bilibili.com/video Ayumi Hamasaki live", max_results=4
        )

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
        self.assertIs(services.TOOL_DISPATCH["cari_gambar"], services.tool_image_search)
        self.assertIs(services.TOOL_DISPATCH["cari_video"], services.tool_video_search)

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

    def test_video_embed_supports_short_youtube_and_bilibili_av_links(self):
        self.assertEqual(
            services._safe_video_embed("https://youtu.be/AbCdEf12345"),
            ("YouTube", "https://www.youtube-nocookie.com/embed/AbCdEf12345"),
        )
        self.assertEqual(
            services._safe_video_embed("https://www.bilibili.com/video/av123456/"),
            ("Bilibili", "https://player.bilibili.com/player.html?aid=123456"),
        )

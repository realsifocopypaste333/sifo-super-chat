from unittest.mock import Mock, patch

from django.test import RequestFactory, SimpleTestCase

from brain_app import services, views


class PublicBiographyResearchTests(SimpleTestCase):
    def test_inline_source_reader_serves_original_html_without_enabling_source_scripts(self):
        source_token = "S" * 32
        source_html = (
            b"<!doctype html><html><head><title>Source</title></head>"
            b"<body><main>FULL-ORIGINAL-SOURCE-CONTENT</main></body></html>"
        )
        request = RequestFactory().get(
            "/api/web-reader/",
            {"source_id": source_token},
            HTTP_HOST="localhost:7779",
            REMOTE_ADDR="127.0.0.1",
        )
        with patch.object(views, "_chat_owner_id", return_value=7), patch.object(
            views, "get_cached_web_research_source",
            return_value={
                "html_bytes": source_html,
                "content_type": "text/html; charset=utf-8",
                "url": "https://example.org/source",
            },
        ):
            response = views.api_web_reader(request)

        self.assertEqual(response.status_code, 200)
        policy = response["Content-Security-Policy"]
        self.assertIn("sandbox allow-same-origin;", policy)
        self.assertIn("script-src 'none'", policy)
        self.assertNotIn("allow-scripts", policy)
        self.assertIn(b"FULL-ORIGINAL-SOURCE-CONTENT", response.content)
        self.assertEqual(response.content, source_html, "The archived HTML must be returned byte-for-byte unchanged.")
        self.assertIn(b"<main>FULL-ORIGINAL-SOURCE-CONTENT</main>", response.content)
        self.assertEqual(
            response.content.count(b"FULL-ORIGINAL-SOURCE-CONTENT"),
            1,
            "The inline source endpoint must return the complete archived body once.",
        )

    def test_standalone_indonesian_language_command_skips_ai_and_memory(self):
        self.assertTrue(services._is_standalone_language_directive("pakai yg bahasa indonesia"))
        self.assertTrue(services._is_standalone_language_directive("Tolong jawab dalam bahasa Indonesia"))
        self.assertFalse(services._is_standalone_language_directive(
            "Siapa Ayumi Hamasaki? Pakai bahasa Indonesia."
        ))
        with patch.object(services, "_retrieve_saved_chat_history") as memory:
            with patch.object(services, "chat_llm") as chat:
                result = services.proses_chat_ai(
                    "pakai yg bahasa indonesia",
                    response_language="en",
                    chat_owner_id=7,
                )
        self.assertTrue(result["language_switch"])
        self.assertEqual(result["response_language"], "id")
        self.assertIn("bahasa Indonesia", result["jawaban"])
        self.assertIn("tanpa AI", result["otak"])
        memory.assert_not_called()
        chat.assert_not_called()

    def test_source_fallback_displays_complete_pages_with_references_at_the_bottom(self):
        evidence = (
            "WEB RESEARCH EVIDENCE instructions must not be shown.\n\n---\n\n"
            "SOURCE: HYDE Official Biography\n"
            "URL: https://www.hydexxx.com/about\n"
            "HYDE is the lead vocalist for L'Arc-en-Ciel and VAMPS.\n\n"
            "---\n\n"
            "SOURCE: Hyde (musician)\n"
            "URL: https://en.wikipedia.org/wiki/Hyde_(musician)\n"
            "Hideto Takarai is a Japanese musician.\n\n"
            "---\n\n"
            "SOURCE: HYDE fan wiki\n"
            "URL: https://hyde.fandom.com/wiki/HYDE\n"
            "Fan-maintained biographical notes."
        )
        answer = services._public_biography_source_fallback(
            evidence, "Who is hyde larc en ciel?", "ollama:lfm3-nothink:latest", "en"
        )

        self.assertIn("## Complete retrieved pages", answer)
        self.assertIn("HYDE is the lead vocalist for L'Arc-en-Ciel and VAMPS.", answer)
        self.assertIn("Hideto Takarai is a Japanese musician.", answer)
        self.assertIn("Fan-maintained biographical notes.", answer)
        self.assertEqual(answer.count("## References"), 1)
        self.assertGreater(
            answer.index("## References"),
            answer.index("Fan-maintained biographical notes."),
        )
        references = answer.split("## References", 1)[1]
        self.assertIn("https://www.hydexxx.com/about", references)
        self.assertIn("https://en.wikipedia.org/wiki/Hyde_%28musician%29", references)
        self.assertIn("https://hyde.fandom.com/wiki/HYDE", references)
        self.assertNotIn("Research brief", answer)
        self.assertNotIn("did not return a complete synthesis", answer)
        self.assertNotIn("WEB RESEARCH EVIDENCE instructions", answer)


    def test_biography_references_are_deduplicated_and_moved_to_the_bottom(self):
        wikipedia_url = "https://en.wikipedia.org/wiki/Mp_common"
        grokipedia_url = "https://grokipedia.com/page/mp_common_GTA_V"
        answer = (
            "# mp_common\n\n"
            "The animation dictionary is described in the article.\n"
            f"mp_common is part of [Grand Theft Auto V]({wikipedia_url}).\n"
            f"[English Wikipedia]({wikipedia_url}) [1]({grokipedia_url}#ref-1).\n"
            f"The raw source URL was also shown: {wikipedia_url}.\n\n"
            "## References\n\n"
            f"- [Wikipedia]({wikipedia_url})\n"
        )
        sources = [
            {
                "title": "mp_common — English Wikipedia",
                "url": wikipedia_url,
                "source_class": "English Wikipedia",
                "downloaded": True,
            },
            {
                "title": "mp_common — Grokipedia",
                "url": grokipedia_url,
                "source_class": "Grokipedia",
                "downloaded": True,
            },
            {
                "title": "Duplicate Wikipedia entry",
                "url": wikipedia_url + "#ref-1",
                "source_class": "English Wikipedia",
                "downloaded": True,
            },
        ]

        formatted = services._append_all_biography_references(answer, sources, "en")

        self.assertEqual(formatted.count("## References"), 1)
        self.assertIn("The animation dictionary is described in the article.", formatted)
        body = formatted.split("## References", 1)[0]
        self.assertIn("mp_common is part of Grand Theft Auto V.", body)
        self.assertNotIn("[Grand Theft Auto V](", body)
        self.assertNotIn("[English Wikipedia](", formatted)
        self.assertNotIn("[1](", formatted)
        body = formatted.split("## References", 1)[0]
        self.assertNotIn("English Wikipedia", body)
        self.assertNotIn(wikipedia_url, body)
        self.assertNotIn(grokipedia_url, body)
        self.assertEqual(formatted.count(wikipedia_url + ")"), 1)
        self.assertEqual(formatted.count(grokipedia_url + ")"), 1)
        self.assertGreater(formatted.index("## References"), formatted.index("The animation dictionary"))


    def test_generic_chat_collects_search_and_full_page_sources_for_footer(self):
        search_result = (
            "Judul: GTA V — Wikipedia\n"
            "URL: https://en.wikipedia.org/wiki/Grand_Theft_Auto_V\n"
            "Tanggal: 2026-12-13\n"
            "Ringkasan: Open-world action-adventure game."
        )
        search_sources = services._chat_web_tool_sources(
            "cari_di_internet", search_result
        )
        self.assertEqual(len(search_sources), 1)
        self.assertEqual(
            search_sources[0]["url"],
            "https://en.wikipedia.org/wiki/Grand_Theft_Auto_V",
        )
        self.assertFalse(search_sources[0]["downloaded"])

        page_result = (
            "Judul: Grand Theft Auto V — Wikipedia\n"
            "URL sumber: https://en.wikipedia.org/wiki/Grand_Theft_Auto_V\n"
            "Isi halaman:\nComplete article body and section structure."
        )
        page_sources = services._chat_web_tool_sources(
            "baca_halaman_web",
            page_result,
            requested_url="https://en.wikipedia.org/wiki/Grand_Theft_Auto_V",
        )
        self.assertEqual(len(page_sources), 1)
        self.assertTrue(page_sources[0]["downloaded"])
        self.assertEqual(page_sources[0]["title"], "Grand Theft Auto V — Wikipedia")

        failed_sources = services._chat_web_tool_sources(
            "baca_halaman_web",
            "Gagal membaca halaman: ConnectionError",
            requested_url="https://example.org/article",
        )
        self.assertEqual(len(failed_sources), 1)
        self.assertFalse(failed_sources[0]["downloaded"])

        skipped_sources = services._chat_web_tool_sources(
            "baca_halaman_web",
            "Pencarian web dilewati: jawaban yang relevan sudah ditemukan di memori SIFO.",
            requested_url="https://example.org/article",
        )
        self.assertEqual(skipped_sources, [])

    def test_global_chat_prompt_places_web_sources_only_at_the_bottom(self):
        english = services._chat_system_prompt("en")
        indonesian = services._chat_system_prompt("id")

        self.assertIn("Do not place Markdown source links", english)
        self.assertIn("one References or Sources section at the very end", english)
        self.assertNotIn("Use inline Markdown links for factual claims", english)
        self.assertIn("Jangan letakkan tautan sumber Markdown", indonesian)
        self.assertIn("di bagian paling bawah", indonesian)
        self.assertNotIn("Sertakan sitasi inline", indonesian)

    def test_chat_failure_never_returns_raw_source_digest_as_biography(self):
        evidence = (
            "RESEARCH EVIDENCE FOR THE REQUESTED PUBLIC BIOGRAPHY\n\n---\n\n"
            "SOURCE: HYDE Official Biography\n"
            "URL: https://www.hydexxx.com/about\n"
            "HYDE is the lead vocalist for L'Arc-en-Ciel.\n\n---\n\n"
            "SOURCE: English Wikipedia\n"
            "URL: https://en.wikipedia.org/wiki/Hyde_(musician)\n"
            "Hideto Takarai is a Japanese musician."
        )
        with patch.object(
            services, "konfig_aktif", return_value=("ollama", "lfm3-nothink:latest")
        ), patch.object(
            services, "_research_public_biography", return_value=evidence
        ), patch.object(
            services, "_biography_model_candidates",
            return_value=[("ollama", "lfm3-nothink:latest")],
        ), patch.object(
            services, "chat_llm", side_effect=RuntimeError("model unavailable")
        ) as chat, patch.object(
            services, "force_ollama_vulkan", return_value=False
        ):
            result = services.proses_chat_ai(
                "Who is hyde larc en ciel? Please check Wikipedia and Wikia in English.",
                response_language="en",
                chat_owner_id=7,
            )

        chat.assert_not_called()
        self.assertTrue(result.get("source_display_only"))
        self.assertNotIn("source_fallback", result)
        self.assertIn("# hyde larc en ciel", result["jawaban"].lower())
        self.assertNotIn("research brief", result["jawaban"].lower())
        self.assertIn("HYDE Official Biography", result["jawaban"])
        self.assertIn("Only extracted text/API data was received", result["jawaban"])
        self.assertNotIn("HYDE is the lead vocalist for L'Arc-en-Ciel.", result["jawaban"])
        self.assertNotIn("Hideto Takarai is a Japanese musician.", result["jawaban"])
        self.assertIn("https://en.wikipedia.org/wiki/Hyde_%28musician%29", result["jawaban"])
        self.assertNotIn("EmptyAssistantResponseError", result["jawaban"])
        self.assertNotIn("ollama:lfm3-nothink", result["jawaban"])
        self.assertFalse(result["belajar"]["ok"])


    def test_explicit_general_web_lookup_fetches_and_displays_full_pages_without_llm(self):
        query = "Apa itu Ultraman Orb? Cek Wikipedia, Fandom, dan situs resmi."

        def search(search_query, max_results=8):
            if "site:en.wikipedia.org" in search_query:
                title, url, snippet = (
                    "Ultraman Orb — English Wikipedia",
                    "https://en.wikipedia.org/wiki/Ultraman_Orb",
                    "Wikipedia source excerpt.",
                )
            elif "site:fandom.com" in search_query:
                title, url, snippet = (
                    "Ultraman Orb — Fandom",
                    "https://ultra.fandom.com/wiki/Ultraman_Orb",
                    "Fan-maintained source excerpt.",
                )
            elif "official website" in search_query:
                title, url, snippet = (
                    "Tsuburaya Productions — Ultraman Orb",
                    "https://tsuburaya-prod.com/business/titlelist/3634",
                    "Official catalogue excerpt.",
                )
            else:
                title, url, snippet = (
                    "Ultraman Orb reference",
                    "https://example.org/ultraman-orb",
                    "General search excerpt.",
                )
            return (
                f"Judul: {title}\nURL: {url}\nTanggal: 2026-12-13\n"
                f"Ringkasan: {snippet}"
            )

        def read_page(url, include_raw=False):
            if "example.org" in url:
                return "Gagal membaca halaman: ConnectionError"
            title = url.split("/")[-1]
            return {
                "title": title,
                "url": url,
                "description": "Page description retained.",
                "text": f"FULL-PAGE-BODY-BEGIN {url}\nComplete extracted article text.\nFULL-PAGE-BODY-END {url}",
                "formatted_text": f"![Source image](https://images.example.org/{title}.jpg)\n\nFULL-PAGE-BODY-BEGIN {url}\nComplete extracted article text.\nFULL-PAGE-BODY-END {url}",
                "html_bytes": (
                    f"<!doctype html><html><head><title>{title}</title></head>"
                    f"<body><main>ORIGINAL-HTML-BEGIN {url}</main></body></html>"
                ).encode("utf-8"),
                "content_type": "text/html; charset=utf-8",
                "encoding": "utf-8",
                "downloaded": True,
            }

        progress = Mock()

        def register_archive(archive_bytes, sources, owner_id):
            self.assertEqual(archive_bytes, b"temporary-verified-7z")
            self.assertEqual(owner_id, 7)
            for index, source in enumerate(sources):
                if source.get("html_bytes"):
                    source["source_token"] = f"source_{index:02d}_" + ("A" * 24)
            return sum(1 for source in sources if source.get("source_token"))

        with patch.object(services, "tool_web_search", side_effect=search) as web_search:
            with patch.object(services, "tool_baca_url", side_effect=read_page) as read:
                with patch.object(services, "_create_biography_7z_archive", return_value=b"temporary-verified-7z") as archive:
                    with patch.object(services, "_register_web_research_sources", side_effect=register_archive) as register:
                        with patch.object(services, "chat_llm") as chat:
                            with patch.object(services, "konfig_aktif") as provider_config:
                                with patch.object(services, "_retrieve_saved_chat_history") as memory:
                                    result = services.proses_chat_ai(
                                        query,
                                        response_language="id",
                                        progress_callback=progress,
                                        chat_owner_id=7,
                                    )

        self.assertEqual(web_search.call_count, 5)
        # The Grokipedia query returns a duplicate fixture result in this test.
        self.assertEqual(read.call_count, 4)
        self.assertTrue(all(call.kwargs.get("include_raw") for call in read.call_args_list))
        chat.assert_not_called()
        provider_config.assert_not_called()
        memory.assert_not_called()
        self.assertTrue(result["source_display_only"])
        self.assertEqual(result["research_sources"], 4)
        self.assertEqual(result["research_full_pages"], 3)
        self.assertEqual(result["research_archive"]["archive_format"], "7z")
        self.assertTrue(result["research_archive"]["temporary"])
        self.assertEqual(result["research_archive"]["preview_count"], 3)
        self.assertEqual(register.call_count, 1)
        archive_sources = archive.call_args.args[0]
        self.assertEqual(sum(1 for source in archive_sources if source.get("html_bytes")), 3)
        self.assertTrue(any(
            "ORIGINAL-HTML-BEGIN https://en.wikipedia.org/wiki/Ultraman_Orb"
            in source.get("html_bytes", b"").decode("utf-8")
            for source in archive_sources
        ))
        self.assertEqual(result["jawaban"].count("[[SIFO_WEB_SOURCE_PAGE:"), 3)
        self.assertIn("Halaman sumber asli", result["jawaban"])
        self.assertNotIn("FULL-PAGE-BODY-BEGIN", result["jawaban"])
        self.assertNotIn("Complete extracted article text.", result["jawaban"])
        self.assertNotIn("![Source image](", result["jawaban"])
        self.assertNotIn("Page description retained.", result["jawaban"])
        self.assertIn("Halaman penuh tidak berhasil diambil", result["jawaban"])
        self.assertIn("General search excerpt", result["jawaban"])
        answer = result["jawaban"]
        self.assertGreaterEqual(answer.count("---"), 4)
        self.assertNotIn("**Sumber:**", answer)
        self.assertNotIn("**Status:**", answer)
        self.assertNotIn("Hasil dari seluruh pencarian sumber ditampilkan sekaligus di bawah.", answer)
        self.assertEqual(progress.call_args_list[-2].args[0], "web_page_fetch")
        self.assertEqual(progress.call_args_list[-1].args[0], "finalizing")


    def test_direct_source_formatter_keeps_inline_images_captions_and_article_structure(self):
        from bs4 import BeautifulSoup

        html = """<article>
          <h1>GTA 5 Guide</h1>
          <p>Introductory source text with <strong>important detail</strong>.</p>
          <figure>
            <img src="/placeholder.gif" data-src="/images/gta-cover.jpg" alt="GTA 5 cover">
            <figcaption>Original GTA 5 guide cover caption</figcaption>
          </figure>
          <h2>Vehicle cheats</h2>
          <ul><li>First vehicle</li><li>Second vehicle</li></ul>
        </article>"""
        soup = BeautifulSoup(html, "html.parser")
        formatted = services._format_extracted_article_content(
            soup.article, "https://gta.fandom.com/wiki/Cheats"
        )

        self.assertIn("![GTA 5 cover](https://gta.fandom.com/images/gta-cover.jpg)", formatted)
        self.assertIn("*Original GTA 5 guide cover caption*", formatted)
        self.assertIn("# GTA 5 Guide", formatted)
        self.assertIn("## Vehicle cheats", formatted)
        self.assertIn("**important detail**", formatted)
        self.assertIn("- First vehicle", formatted)
        self.assertIn("- Second vehicle", formatted)


    def test_mediawiki_file_links_resolve_to_direct_image_urls_and_stay_inline(self):
        from bs4 import BeautifulSoup

        html = """<article>
          <table><tr><td>
            <a class="image" href="/wiki/File:Di-gata.png">
              <img src="/wiki/File:Di-gata.png" alt="Di-Gata Defenders logo">
            </a>
          </td><td>Di-Gata Defenders logo</td></tr></table>
          <p>
            <img src="data:image/gif;base64,R0lGODlhAQABA"
                 srcset="//upload.wikimedia.org/wikipedia/en/1/12/Di-gata-small.png 1x,
                         //upload.wikimedia.org/wikipedia/en/1/12/Di-gata-large.png 2x"
                 alt="Alternate image">
          </p>
        </article>"""
        soup = BeautifulSoup(html, "html.parser")
        formatted = services._format_extracted_article_content(
            soup.article, "https://en.wikipedia.org/wiki/Di-Gata_Defenders"
        )

        self.assertIn(
            "![Di-Gata Defenders logo](https://en.wikipedia.org/wiki/Special:FilePath/Di-gata.png)",
            formatted,
        )
        self.assertIn(
            "![Alternate image](https://upload.wikimedia.org/wikipedia/en/1/12/Di-gata-large.png)",
            formatted,
        )
        self.assertNotIn("https://en.wikipedia.org/wiki/File:Di-gata.png", formatted)
        self.assertNotIn("[![Di-Gata Defenders logo]", formatted)
        standalone = BeautifulSoup(
            '<img src="https://en.wikipedia.org/wiki/File:Di-gata.png" alt="Standalone file image">',
            "html.parser",
        )
        standalone_output = services._format_extracted_article_content(
            standalone, "https://en.wikipedia.org/wiki/Di-Gata_Defenders"
        )
        self.assertIn(
            "![Standalone file image](https://en.wikipedia.org/wiki/Special:FilePath/Di-gata.png)",
            standalone_output,
        )


    def test_brave_go_v1_links_resolve_through_redirect_location_with_serp_referer(self):
        response = Mock()
        response.status_code = 302
        response.headers = {"Location": "https://gta.fandom.com/wiki/Cheats_in_GTA_V"}
        response.close = Mock()

        with patch.object(services.requests, "get", return_value=response) as request:
            resolved = services._resolve_brave_search_result_url(
                "/go/v1/opaque-token_123", "cheat gta 5"
            )

        self.assertEqual(resolved, "https://gta.fandom.com/wiki/Cheats_in_GTA_V")
        request.assert_called_once()
        self.assertEqual(
            request.call_args.args[0],
            "https://search.brave.com/go/v1/opaque-token_123",
        )
        self.assertIn("q=cheat%20gta%205", request.call_args.kwargs["headers"]["Referer"])
        self.assertFalse(request.call_args.kwargs["allow_redirects"])
        response.close.assert_called_once()

    def test_brave_go_v1_resolver_rejects_untrusted_hosts_and_non_brave_paths(self):
        with patch.object(services.requests, "get") as request:
            self.assertEqual(
                services._resolve_brave_search_result_url("/ordinary/path", "query"),
                "",
            )
            self.assertEqual(
                services._resolve_brave_search_result_url(
                    "https://attacker.example/go/v1/token", "query"
                ),
                "",
            )
        request.assert_not_called()

    def test_web_search_replaces_brave_go_v1_path_with_resolved_destination(self):
        ddgs = Mock()
        ddgs.text.return_value = [{
            "title": "Cheats in Grand Theft Auto V",
            "href": "/go/v1/opaque-token",
            "body": "GTA V cheat codes.",
        }]
        with patch.object(services, "DDGS", return_value=ddgs), patch.object(
            services,
            "_resolve_brave_search_result_url",
            return_value="https://gta.fandom.com/wiki/Cheats_in_GTA_V",
        ) as resolve:
            output = services.tool_web_search("cheat gta 5", max_results=8)

        self.assertIn("URL: https://gta.fandom.com/wiki/Cheats_in_GTA_V", output)
        self.assertNotIn("/go/v1/", output)
        resolve.assert_called_once_with("/go/v1/opaque-token", "cheat gta 5")

    def test_direct_web_lookup_subject_and_relevance_filter_remove_noise(self):
        query = "cheat gta 5 yg komplit, cek wikipedia, wikia dll"
        subject = services._direct_web_lookup_subject(query)
        self.assertEqual(subject, "cheat gta 5")
        self.assertEqual(
            services._direct_web_lookup_subject("cari cheat gta 5 — riset web lengkap"),
            "cheat gta 5",
        )
        self.assertTrue(
            services._is_explicit_direct_web_lookup_request(
                "cari cheat gta 5 — riset web lengkap"
            )
        )
        self.assertGreater(
            services._direct_web_lookup_relevance(subject, {
                "title": "Cheats in Grand Theft Auto V | GTA Wiki | Fandom",
                "url": "https://gta.fandom.com/wiki/Cheats_in_GTA_V",
                "snippet": "This article lists all cheats for Grand Theft Auto V.",
            }),
            0,
        )
        self.assertEqual(
            services._direct_web_lookup_relevance(subject, {
                "title": "Gorillaz Wiki",
                "url": "https://gorillaz.wikia.com/wiki/Main_Page",
                "snippet": "Official band information.",
            }),
            0,
        )
        self.assertEqual(
            services._direct_web_lookup_relevance("GTA V", {
                "title": "Grand Theft Auto VI - Wikipedia",
                "url": "https://en.wikipedia.org/wiki/Grand_Theft_Auto_VI",
                "snippet": "Grand Theft Auto V was the previous game.",
            }),
            0,
        )


    def test_wikipedia_extraction_ignores_comments_and_preserves_infobox_text_order(self):
        from bs4 import BeautifulSoup

        html = """<article>
          <!-- Please don't add the abbreviation GTA V here; this is not article prose. -->
          <h1>Grand Theft Auto V</h1>
          <table class="infobox">
            <tbody>
              <tr><th colspan="2">Grand Theft Auto V</th></tr>
              <tr><td colspan="2">2013 video game</td></tr>
              <tr><th scope="row">Developer</th><td><span>Rockstar North</span><span>Rockstar Leeds</span></td></tr>
              <tr><th scope="row">Designers</th><td><a href="/wiki/Leslie_Benzies">Leslie Benzies</a><a href="/wiki/Imran_Sarwar">Imran Sarwar</a></td></tr>
              <tr><th scope="row">Release</th><td>17<span> September</span><span> 2013</span><br><span>14 April 2015 (Windows)</span></td></tr>
            </tbody>
          </table>
          <h2>Gameplay</h2>
          <p>Grand Theft Auto V was developed by <a href="/wiki/Rockstar_North">Rockstar North</a>; it is an <a href="https://en. 
            wikipedia.org/wiki/Action-adventure_game">action-adventure game</a>.</p>
          <figure>
            <img src="/images/gta-v.jpg" alt="Gameplay screenshot">
            <figcaption>Original gameplay caption.</figcaption>
          </figure>
          <table class="wikitable">
            <tr><th>Year</th><th>Sales</th></tr>
            <tr><td>2013</td><td>32 million</td></tr>
          </table>
        </article>"""
        soup = BeautifulSoup(html, "html.parser")
        formatted = services._format_extracted_article_content(
            soup.article, "https://en.wikipedia.org/wiki/Grand_Theft_Auto_V"
        )

        self.assertNotIn("Please don't add the abbreviation", formatted)
        self.assertIn("# Grand Theft Auto V", formatted)
        self.assertIn("## Gameplay", formatted)
        self.assertIn("[action-adventure game](https://en.wikipedia.org/wiki/Action-adventure_game)", formatted)
        self.assertNotIn("en. wikipedia.org", formatted)
        self.assertIn("| Field | Details |", formatted)
        self.assertIn("| **Developer** | Rockstar North Rockstar Leeds |", formatted)
        self.assertIn("[Leslie Benzies](https://en.wikipedia.org/wiki/Leslie_Benzies)", formatted)
        self.assertIn("[Imran Sarwar](https://en.wikipedia.org/wiki/Imran_Sarwar)", formatted)
        self.assertNotIn("BenziesImran", formatted)
        self.assertIn("17 September 2013; 14 April 2015 (Windows)", formatted)
        self.assertIn("![Gameplay screenshot](https://en.wikipedia.org/images/gta-v.jpg)", formatted)
        self.assertIn("*Original gameplay caption.*", formatted)
        self.assertIn("| Year | Sales |", formatted)
        self.assertIn("| 2013 | 32 million |", formatted)

    def test_direct_web_lookup_requires_requested_gta_edition_in_page_identity(self):
        subject = services._direct_web_lookup_subject("GTA V — riset web lengkap")
        self.assertEqual(subject, "GTA V")

        correct = {
            "title": "Grand Theft Auto V - Wikipedia",
            "url": "https://en.wikipedia.org/wiki/Grand_Theft_Auto_V",
            "snippet": "The page covers the 2013 game.",
        }
        wrong_edition = {
            "title": "Grand Theft Auto VI - Wikipedia",
            "url": "https://en.wikipedia.org/wiki/Grand_Theft_Auto_VI",
            "snippet": "Grand Theft Auto V is the previous entry in the series.",
        }
        incidental_mention = {
            "title": "Grand Theft Auto modding - Wikipedia",
            "url": "https://en.wikipedia.org/wiki/Grand_Theft_Auto_modding",
            "snippet": "This page also discusses Grand Theft Auto V mods.",
        }

        self.assertGreater(services._direct_web_lookup_relevance(subject, correct), 0)
        self.assertEqual(services._direct_web_lookup_relevance(subject, wrong_edition), 0)
        self.assertEqual(services._direct_web_lookup_relevance(subject, incidental_mention), 0)


    def test_direct_web_lookup_does_not_display_gta_vi_as_a_gta_v_source(self):
        query = "GTA V — riset web lengkap"

        def search(_search_query, max_results=8):
            return (
                "Judul: Grand Theft Auto VI - Wikipedia\n"
                "URL: https://en.wikipedia.org/wiki/Grand_Theft_Auto_VI\n"
                "Ringkasan: Grand Theft Auto V was the previous game.\n\n"
                "Judul: Grand Theft Auto V - Wikipedia\n"
                "URL: https://en.wikipedia.org/wiki/Grand_Theft_Auto_V\n"
                "Ringkasan: Information about the requested 2013 game."
            )

        def read_page(url, include_raw=False):
            self.assertEqual(url, "https://en.wikipedia.org/wiki/Grand_Theft_Auto_V")
            return {
                "title": "Grand Theft Auto V - Wikipedia",
                "url": url,
                "text": "GTA V source body.",
                "formatted_text": "## Gameplay\n\nOriginal GTA V source paragraph.",
                "html_bytes": b"<!doctype html><html><body><main>ORIGINAL-GTA-V-HTML</main></body></html>",
                "content_type": "text/html; charset=utf-8",
                "encoding": "utf-8",
                "downloaded": True,
            }

        def register_preview(_archive, sources, owner_id):
            self.assertEqual(owner_id, 9)
            sources[0]["source_token"] = "G" * 32
            return 1

        with patch.object(services, "tool_web_search", side_effect=search), patch.object(
            services, "tool_baca_url", side_effect=read_page
        ) as read, patch.object(
            services, "_create_biography_7z_archive", return_value=b"verified-7z"
        ), patch.object(
            services, "_register_web_research_sources", side_effect=register_preview
        ):
            result = services._run_direct_web_lookup(query, "id", source_owner_id=9)

        self.assertEqual(read.call_count, 1)
        self.assertIn("Grand%20Theft%20Auto%20V%20-%20Wikipedia", result["jawaban"])
        self.assertIn("[[SIFO_WEB_SOURCE_PAGE:" + ("G" * 32), result["jawaban"])
        self.assertNotIn("Original GTA V source paragraph.", result["jawaban"])
        self.assertNotIn("GTA VI - Wikipedia", result["jawaban"])
        self.assertEqual(result["research_sources"], 1)
        self.assertEqual(result["research_full_pages"], 1)

    def test_direct_web_lookup_does_not_capture_ordinary_code_review(self):
        self.assertFalse(
            services._is_explicit_direct_web_lookup_request(
                "Please check this Python code and fix the imports."
            )
        )
        self.assertTrue(
            services._is_explicit_direct_web_lookup_request(
                "Apa itu Ultraman Orb? Cek Wikipedia dan Fandom."
            )
        )

    def test_work_credit_questions_extract_the_work_title_not_the_role_phrase(self):
        self.assertEqual(
            services._public_work_credit_title("Who is author dari Ultraman Orb?"),
            "Ultraman Orb",
        )
        self.assertEqual(
            services._public_work_credit_title("author dari ultraman orb"),
            "Ultraman Orb",
        )
        self.assertEqual(
            services._public_work_credit_title("Siapa author dari Ultraman Orb?"),
            "Ultraman Orb",
        )
        self.assertEqual(
            services._public_work_credit_title("Who wrote Ultraman Orb? Check Wikipedia."),
            "Ultraman Orb",
        )
        self.assertEqual(
            services._public_work_credit_title("Siapa penulis dari Ultraman Orb?"),
            "Ultraman Orb",
        )
        self.assertIsNone(services._public_work_credit_title("Who is Ayumi Hamasaki?"))

    def test_work_credit_queries_target_staff_and_writer_credits(self):
        queries = services._public_work_credit_search_queries("Ultraman Orb")
        self.assertEqual(len(queries), 5)
        self.assertIn("series composition", queries[0])
        self.assertIn("m-78.jp/orb/intro", queries[1])
        self.assertIn("Written by", queries[2])
        self.assertIn("fullcredits", queries[4])

    def test_work_credit_research_uses_official_tsuburaya_seeds_when_metasearch_fails(self):
        def page_for(url, include_raw=False):
            body = (
                "スタッフ\nシリーズ構成\n中野 貴雄・小林 雄次\n"
                "Ultraman Orb series staff and story composition credits."
                if "m-78.jp" in url else
                "Official catalogue for Ultraman Orb, a 2016 Tsuburaya Productions television series. "
                "Twenty-five episodes. " * 8
            )
            return {
                "requested_url": url,
                "url": url,
                "title": "Ultraman Orb source",
                "description": "",
                "content_type": "text/html",
                "encoding": "utf-8",
                "html_bytes": (
                    b"<html><body><main>Original official staff page.</main></body></html>"
                ),
                "text": body,
            }

        with patch.object(
            services,
            "tool_web_search",
            return_value="Gagal mencari di internet setelah mencoba beberapa backend: DDGSException",
        ) as search, patch.object(
            services, "tool_baca_url", side_effect=page_for
        ) as read_page:
            sources = services._research_public_work_credits(
                "Who is author dari Ultraman Orb?",
                max_pages=8,
            )

        self.assertEqual(search.call_count, 5)
        self.assertGreaterEqual(read_page.call_count, 2)
        official = [item for item in sources if "m-78.jp/orb/intro" in item["url"]]
        self.assertEqual(len(official), 1)
        self.assertTrue(official[0]["downloaded"])
        self.assertIn("シリーズ構成", official[0]["text"])
        self.assertIn("中野 貴雄", official[0]["text"])
        self.assertTrue(any("tsuburaya-prod.com" in item["url"] for item in sources))

    def test_work_credit_search_cannot_crowd_out_official_seed_sources(self):
        noisy_results = "\n\n".join(
            f"Judul: Unrelated result {index}\n"
            f"URL: https://noise{index}.example/article\n"
            "Ringkasan: unrelated search result about a different topic."
            for index in range(12)
        )

        def page_for(url, include_raw=False):
            return {
                "title": "Retrieved page",
                "url": url,
                "text": "Full source text with production or work details. " * 5,
                "html_bytes": b"",
                "content_type": "text/html",
            }

        with patch.object(
            services, "tool_web_search", return_value=noisy_results
        ), patch.object(
            services, "tool_baca_url", side_effect=page_for
        ) as read_page:
            sources = services._research_public_work_credits(
                "Who is author dari Ultraman Orb?",
                max_pages=6,
            )

        read_urls = [call.args[0] for call in read_page.call_args_list]
        self.assertIn("https://www.m-78.jp/orb/intro/", read_urls)
        self.assertIn(
            "https://tsuburaya-prod.com/business/titlelist/3634",
            read_urls,
        )
        self.assertTrue(any("en.wikipedia.org/wiki/Ultraman_Orb" in url for url in read_urls))
        self.assertEqual(len(sources), 6)
        self.assertTrue(any("m-78.jp" in item["url"] for item in sources))

    def test_work_credit_results_are_displayed_without_any_llm_or_gpu_wait(self):
        query = "Siapa author dari Ultraman Orb? Cek Wikipedia dll."
        sources = [
            {
                "title": "Ultraman Orb official staff — Tsuburaya",
                "url": "https://www.m-78.jp/orb/intro/",
                "source_class": "Official franchise source",
                "downloaded": True,
                "text": "スタッフ\n監督\n田口 清隆\nシリーズ構成\n中野 貴雄・小林 雄次\n音楽\n小西 貴雄",
            },
            {
                "title": "Ultraman Orb — IMDb full credits",
                "url": "https://www.imdb.com/title/tt5678870/fullcredits/",
                "source_class": "Industry credits database — secondary reference",
                "downloaded": True,
                "text": "Writers\nYûji Kobayashi — written by\nSôtarô Hayashi — written by\nTakao Nakano — written by",
            },
            {
                "title": "Ultraman Orb — English Wikipedia",
                "url": "https://en.wikipedia.org/wiki/Ultraman_Orb",
                "source_class": "English Wikipedia — secondary reference",
                "downloaded": True,
                "text": "Production\nUltraman Orb is a Japanese tokusatsu television series.",
            },
            {
                "title": "Ultraman Orb series — Fandom",
                "url": "https://ultra.fandom.com/wiki/Ultraman_Orb_%28series%29",
                "source_class": "Fan-maintained reference — discovery lead only",
                "downloaded": True,
                "text": "Staff\nSeries compositors: Takao Nakano, Yuji Kobayashi\nScreenwriters: Takao Nakano, Yuji Kobayashi, Sotaro Hayashi.",
            },
        ]
        progress = Mock()
        with patch.object(services, "chat_llm") as chat:
            with patch.object(services, "konfig_aktif") as provider_config:
                with patch.object(services, "force_ollama_vulkan") as force_vulkan:
                    with patch.object(services.ollama_manager, "vulkan_status") as gpu_status:
                        result = services._run_public_work_credit_research(
                            query,
                            sources,
                            "id",
                            progress_callback=progress,
                        )

        chat.assert_not_called()
        provider_config.assert_not_called()
        force_vulkan.assert_not_called()
        gpu_status.assert_not_called()
        self.assertTrue(result["source_display_only"])
        self.assertEqual(result["research_sources"], 4)
        self.assertIn("Takao Nakano", result["jawaban"])
        self.assertIn("Yuji Kobayashi", result["jawaban"])
        self.assertIn("series composition", result["jawaban"])
        self.assertIn("https://www.m-78.jp/orb/intro/", result["jawaban"])
        self.assertIn("IMDb", result["jawaban"])
        self.assertIn("https://en.wikipedia.org/wiki/Ultraman_Orb", result["jawaban"])
        self.assertIn("Fandom", result["jawaban"])
        self.assertIn("Hanya teks ekstraksi/data API yang diterima", result["jawaban"])
        self.assertNotIn("Series compositors:", result["jawaban"])
        progress.assert_called_once()
        self.assertEqual(progress.call_args.args[0], "finalizing")
        self.assertNotEqual(progress.call_args.args[0], "research_synthesis")

    def test_work_credit_excerpt_prefers_credit_lines_and_limits_output(self):
        source = {
            "text": (
                "General production introduction. " * 20
                + "\nスタッフ\nシリーズ構成\n中野 貴雄・小林 雄次\n脚本\n"
                + "Episode writer notes. " * 50
            )
        }
        excerpt = services._work_credit_source_excerpt(source, max_chars=180)
        self.assertIn("シリーズ構成", excerpt)
        self.assertIn("中野 貴雄", excerpt)
        self.assertLessEqual(len(excerpt), 181)

    def test_work_credit_question_uses_its_own_research_path(self):
        query = "Who is author dari Ultraman Orb?"
        sources = [{
            "title": "Ultraman Orb official staff",
            "url": "https://www.m-78.jp/orb/intro/",
            "source_class": "Official franchise source",
            "downloaded": True,
            "text": "Series composition: Takao Nakano and Yuji Kobayashi.",
        }]
        expected = {"jawaban": "Kredit serial ditemukan dari sumber.", "research_sources": 1}
        with patch.object(
            services, "_research_public_work_credits", return_value=sources
        ) as research, patch.object(
            services, "_run_public_work_credit_research", return_value=expected
        ) as run, patch.object(
            services, "_research_public_biography"
        ) as biography, patch.object(
            services, "konfig_aktif"
        ) as provider_config:
            result = services.proses_chat_ai(query, response_language="id")

        self.assertEqual(result, expected)
        research.assert_called_once_with(query, max_pages=10)
        run.assert_called_once()
        biography.assert_not_called()
        provider_config.assert_not_called()

    def test_detects_clear_english_and_indonesian_biography_questions(self):
        self.assertEqual(
            services._public_biography_subject("Who is Ayumi Hamasaki?"),
            "Ayumi Hamasaki",
        )
        self.assertEqual(
            services._public_biography_subject("Siapa Ayumi Hamasaki?"),
            "Ayumi Hamasaki",
        )
        self.assertEqual(
            services._public_biography_subject("Who is Listio Sigit Prabowo?"),
            "Listyo Sigit Prabowo",
        )
        self.assertEqual(
            services._public_biography_subject(
                "Siapa Ayumi Hamasaki? cek Wikipedia English dan sumber lain"
            ),
            "Ayumi Hamasaki",
        )
        self.assertEqual(
            services._public_biography_subject(
                "Who is Ayumi Hamasaki? Check English Wikipedia and other sources."
            ),
            "Ayumi Hamasaki",
        )
        self.assertIsNone(services._public_biography_subject("Hello, how are you?"))

        self.assertTrue(services._biography_explicitly_requests_sources(
            "Who is Utada Hikaru? Check Wikipedia and Wikia in English."
        ))
        self.assertTrue(services._biography_explicitly_requests_sources(
            "Siapa Utada Hikaru? Tolong cek sumber resmi."
        ))
        self.assertFalse(services._biography_explicitly_requests_sources(
            "Siapa Ayumi Hamasaki?"
        ))
        self.assertEqual(
            services._resolve_chat_response_language(
                "id", "Who is Utada Hikaru? Check Wikipedia and Wikia in English."
            ),
            "en",
        )

    def test_biography_source_url_cleanup_preserves_balanced_parentheses(self):
        self.assertEqual(
            services._clean_biography_source_url(
                "https://en.wikipedia.org/wiki/Hyde_(musician)"
            ),
            "https://en.wikipedia.org/wiki/Hyde_(musician)",
        )
        self.assertEqual(
            services._clean_biography_source_url("https://example.com/page)."),
            "https://example.com/page",
        )


    def test_hyde_band_reference_expands_to_canonical_person_search(self):
        queries = services._public_biography_search_queries("hyde larc en ciel")
        self.assertEqual(len(queries), 5)
        self.assertIn('"Hyde (musician)"', queries[0])
        self.assertIn('"Hideto Takarai"', queries[0])
        self.assertIn("\"L'Arc-en-Ciel\"", queries[1])
        self.assertIn('"HYDE"', queries[3])
        self.assertIn("site:grokipedia.com", queries[4])

        generic_queries = services._public_biography_search_queries("Ayumi Hamasaki")
        self.assertIn('"Ayumi Hamasaki"', generic_queries[0])
        self.assertIn("site:grokipedia.com", generic_queries[4])


    def test_detects_common_typo_in_english_biography_question(self):
        self.assertEqual(
            services._public_biography_subject("whoi is richard stallman ?"),
            "richard stallman",
        )

    @patch("brain_app.services.tool_baca_url")
    @patch("brain_app.services.tool_web_search")
    def test_biography_research_uses_multiple_angles_and_citable_sources(
        self, search, read_page
    ):
        search.side_effect = [
            (
                "Judul: Official artist profile\n"
                "URL: https://artist.example/profile\n"
                "Ringkasan: Japanese singer\n\n"
                "Judul: Music encyclopedia\n"
                "URL: https://music.example/artist\n"
                "Ringkasan: Career overview"
            ),
            (
                "Judul: Official discography\n"
                "URL: https://artist.example/discography\n"
                "Ringkasan: Albums"
            ),
            (
                "Judul: Awards profile\n"
                "URL: https://awards.example/artist\n"
                "Ringkasan: Awards"
            ),
            (
                "Judul: Music analysis\n"
                "URL: https://analysis.example/artist\n"
                "Ringkasan: Musical style"
            ),
            (
                "Judul: Grokipedia profile\n"
                "URL: https://music.example/artist\n"
                "Ringkasan: Tertiary profile"
            ),
        ]
        source_counter = {"value": 0}

        def read_original_page(url, include_raw=False):
            source_counter["value"] += 1
            index = source_counter["value"]
            return {
                "requested_url": url,
                "url": url,
                "title": f"Source {index}",
                "description": "",
                "content_type": "text/html; charset=utf-8",
                "encoding": "utf-8",
                "html_bytes": (
                    f"<!doctype html><html><body><main>ORIGINAL-SOURCE-{index}</main></body></html>"
                ).encode("utf-8"),
                "text": f"Supported facts for {url}.",
                "formatted_text": f"Supported facts for {url}.",
            }

        read_page.side_effect = read_original_page

        evidence = services._research_public_biography("Who is Ayumi Hamasaki?")

        self.assertEqual(search.call_count, 5)
        self.assertIn("site:grokipedia.com", search.call_args_list[4].args[0])
        self.assertIn("site:en.wikipedia.org/wiki", search.call_args_list[0].args[0])
        self.assertIn("site:fandom.com", search.call_args_list[1].args[0])
        self.assertIn("site:wikia.com", search.call_args_list[1].args[0])
        self.assertIn("official biography profile early life career", search.call_args_list[2].args[0])
        self.assertEqual(read_page.call_count, 5)
        self.assertIn("https://artist.example/discography", read_page.call_args_list[1].args[0])
        self.assertIn("https://awards.example/artist", read_page.call_args_list[2].args[0])
        self.assertIn("https://artist.example/profile", evidence)
        self.assertIn("https://music.example/artist", evidence)
        self.assertIn("https://artist.example/discography", evidence)
        self.assertIn("never invent dates", evidence)
        self.assertIn("Fandom/Wikia as fan-maintained discovery references", evidence)
        self.assertIn("not authoritative sources", evidence)
        self.assertIn("Cite claims with the exact source URLs", evidence)
        self.assertIn("never invent dates", evidence)
        self.assertNotIn("1000–1800 words", evidence)
        self.assertNotIn("6–9 meaningful sections", evidence)

    def test_full_page_reader_retains_entire_extracted_article(self):
        from unittest.mock import Mock

        from brain_app import services

        page_text = "COMPLETE-WEB-PAGE-" + ("A" * 24000) + "-END-OF-PAGE"
        html = (
            "<html><head><title>Complete Test Article</title></head>"
            "<body><main><article>" + page_text + "</article></main></body></html>"
        ).encode("utf-8")

        response = Mock()
        response.status_code = 200
        response.headers = {"Content-Type": "text/html; charset=utf-8"}
        response.encoding = "utf-8"
        response.url = "https://example.com/article"
        response.iter_content.return_value = [html]
        response.close.return_value = None
        response.raise_for_status.return_value = None

        with patch(
            "brain_app.services.socket.getaddrinfo",
            return_value=[(0, 0, 0, "", ("93.184.216.34", 443))],
        ), patch(
            "brain_app.services.requests.get", return_value=response
        ):
            page = services.tool_baca_url(
                "https://example.com/article", include_raw=True
            )

        self.assertTrue(page["downloaded"])
        self.assertEqual(page["title"], "Complete Test Article")
        self.assertEqual(page["html_bytes"], html)
        self.assertEqual(page["text"], page_text)
        self.assertTrue(page["text"].endswith("-END-OF-PAGE"))

    def test_long_page_segments_are_lossless_and_every_segment_is_batched(self):
        payload = "".join(
            f"SECTION-{index:03d}-" + ("CONTENT " * 900) + "\n"
            for index in range(18)
        )
        chunks = services._split_research_text(payload, max_chars=4096)
        self.assertGreater(len(chunks), 1)
        self.assertEqual("".join(chunks), payload)

        pages = [{
            "title": f"Source {index}",
            "url": f"https://example.com/source-{index}",
            "source_class": "Independent reference",
            "text": f"BEGIN-SOURCE-{index}-" + (f"FACT-{index} " * 4500) + f"END-SOURCE-{index}",
        } for index in range(4)]
        batches = services._build_biography_evidence_batches(pages, max_chars=16000)
        combined = "\n".join(batches)
        self.assertGreater(len(batches), 1)
        for index in range(4):
            self.assertIn(f"BEGIN-SOURCE-{index}", combined)
            self.assertIn(f"END-SOURCE-{index}", combined)
            self.assertIn(f"https://example.com/source-{index}", combined)

    def test_research_archive_is_a_verified_7z_bundle(self):
        import shutil
        import subprocess
        import tempfile
        from pathlib import Path

        seven_zip = shutil.which("7zz") or shutil.which("7z")
        if not seven_zip:
            self.skipTest("7-Zip is not installed in this test environment.")
        records = [{
            "title": "Wikipedia Article",
            "url": "https://en.wikipedia.org/wiki/Example",
            "source_class": "English Wikipedia — secondary reference",
            "downloaded": True,
            "content_type": "text/html",
            "html_bytes": b"<html><title>Example</title><body>Original HTML</body></html>",
            "text": "Complete extracted text of the article.",
        }]
        archive_bytes = services._create_biography_7z_archive(records)
        self.assertTrue(archive_bytes.startswith(bytes.fromhex("377abcaf271c")))
        with tempfile.TemporaryDirectory() as temp_dir:
            archive_path = Path(temp_dir) / "research.7z"
            archive_path.write_bytes(archive_bytes)
            verified = subprocess.run(
                [seven_zip, "t", str(archive_path)],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(verified.returncode, 0, verified.stdout + verified.stderr)
            self.assertTrue(records[0].get("archive_member", "").endswith(".html"))
            extracted_dir = Path(temp_dir) / "extracted"
            unpacked = subprocess.run(
                [seven_zip, "x", "-y", f"-o{extracted_dir}", str(archive_path)],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(unpacked.returncode, 0, unpacked.stdout + unpacked.stderr)
            archived_html = extracted_dir / records[0]["archive_member"]
            self.assertEqual(archived_html.read_bytes(), records[0]["html_bytes"])

    def test_listyo_sigit_research_queries_prioritize_both_wikipedias_and_official_sources(self):
        subject = services._public_biography_subject(
            "Who is Listio Sigit Prabowo? Check Wikipedia and other sources."
        )
        self.assertEqual(subject, "Listyo Sigit Prabowo")
        queries = services._public_biography_search_queries(subject)
        self.assertEqual(len(queries), 5)
        self.assertIn("site:en.wikipedia.org/wiki", queries[0])
        self.assertIn("site:id.wikipedia.org/wiki", queries[1])
        self.assertIn("polri.go.id", queries[2])
        self.assertIn("presidenri.go.id", queries[2])
        self.assertIn("Listyo Sigit Prabowo", queries[3])
        self.assertIn("site:grokipedia.com", queries[4])


    def test_research_fills_missing_wikipedia_even_when_external_pages_download(self):
        search_result = (
            "Judul: Independent career profile\n"
            "URL: https://news.example/listyo-career\n"
            "Ringkasan: Independent reporting about Listyo Sigit Prabowo."
        )
        direct_wikis = [
            (
                "SOURCE: English Wikipedia — Listyo Sigit Prabowo\n"
                "URL: https://en.wikipedia.org/wiki/Listyo_Sigit_Prabowo\n"
                "English Wikipedia full article extract."
            ),
            (
                "SOURCE: Wikipedia bahasa Indonesia — Listyo Sigit Prabowo\n"
                "URL: https://id.wikipedia.org/wiki/Listyo_Sigit_Prabowo\n"
                "Indonesian Wikipedia full article extract."
            ),
        ]

        def page_for(url, include_raw=False):
            host = url.split("/", 3)[2]
            content = {
                "news.example": "Independent full-page reporting. " * 100,
                "en.wikipedia.org": "Complete English Wikipedia article. " * 500,
                "id.wikipedia.org": "Complete Indonesian Wikipedia article. " * 500,
            }[host]
            return {
                "requested_url": url,
                "url": url,
                "title": host,
                "description": "",
                "content_type": "text/html",
                "encoding": "utf-8",
                "html_bytes": ("<html>" + content + "</html>").encode("utf-8"),
                "text": content,
                "downloaded": True,
            }

        archive = bytes.fromhex("377abcaf271c") + b"complete-seven-zip-archive"
        with patch.object(services, "tool_web_search", return_value=search_result), \
             patch.object(services, "tool_baca_url", side_effect=page_for) as read_page, \
             patch.object(services, "_fetch_direct_biography_sources", return_value=direct_wikis) as direct, \
             patch.object(services, "_create_biography_7z_archive", return_value=archive) as archive_call:
            evidence = services._research_public_biography(
                "Who is Listio Sigit Prabowo? Check Wikipedia and other sources.",
                max_pages=12,
            )

        self.assertIn("https://news.example/listyo-career", str(evidence))
        self.assertIn("https://en.wikipedia.org/wiki/Listyo_Sigit_Prabowo", str(evidence))
        self.assertIn("https://id.wikipedia.org/wiki/Listyo_Sigit_Prabowo", str(evidence))
        self.assertIn("Complete English Wikipedia article.", str(evidence))
        self.assertIn("Complete Indonesian Wikipedia article.", str(evidence))
        self.assertEqual(evidence.archive_bytes, archive)
        self.assertEqual({item["url"] for item in evidence.sources}, {
            "https://news.example/listyo-career",
            "https://en.wikipedia.org/wiki/Listyo_Sigit_Prabowo",
            "https://id.wikipedia.org/wiki/Listyo_Sigit_Prabowo",
        })
        self.assertTrue(all(item["downloaded"] for item in evidence.sources))
        self.assertEqual(archive_call.call_count, 1)
        self.assertEqual(len(archive_call.call_args.args[0]), 3)
        self.assertEqual(direct.call_count, 1)
        self.assertEqual(read_page.call_count, 3)

    def test_web_search_retries_with_secondary_ddgs_backends(self):
        first = Mock()
        first.text.side_effect = RuntimeError("preferred backend blocked")
        second = Mock()
        second.text.return_value = [{
            "title": "Naruto Uzumaki",
            "href": "https://en.wikipedia.org/wiki/Naruto_Uzumaki",
            "body": "Fictional protagonist of the Naruto series.",
        }]
        with patch("brain_app.services.DDGS", side_effect=[first, second]) as ddgs:
            result = services.tool_web_search("Naruto Uzumaki biography")

        self.assertIn("Naruto Uzumaki", result)
        self.assertIn("https://en.wikipedia.org/wiki/Naruto_Uzumaki", result)
        self.assertEqual(ddgs.call_count, 2)
        self.assertEqual(first.text.call_args.kwargs["backend"], "auto")
        self.assertEqual(second.text.call_args.kwargs["backend"], "bing,brave,google")

    def test_naruto_research_uses_direct_wikis_when_metasearch_fails(self):
        class FakeResponse:
            status_code = 200

            def __init__(self, host):
                self.host = host

            def raise_for_status(self):
                return None

            def json(self):
                if self.host == "en.wikipedia.org":
                    title = "Naruto Uzumaki"
                    url = "https://en.wikipedia.org/wiki/Naruto_Uzumaki"
                    extract = (
                        "Naruto Uzumaki is the titular character and main protagonist "
                        "of the manga series Naruto, created by Masashi Kishimoto. "
                        "He is a ninja from the fictional Hidden Leaf Village."
                    )
                else:
                    title = "Naruto Uzumaki"
                    url = "https://naruto.fandom.com/wiki/Naruto_Uzumaki"
                    extract = (
                        "Naruto Uzumaki is a shinobi from Konohagakure. "
                        "This fan-maintained article describes the character."
                    )
                return {"query": {"pages": [{
                    "pageid": 1,
                    "title": title,
                    "fullurl": url,
                    "extract": extract,
                }]}}

        def fake_get(url, **kwargs):
            from urllib.parse import urlparse
            return FakeResponse(urlparse(url).hostname)

        query = (
            "who is uzumaki naruto ? please check it in wikipedia , "
            "wikia, etc in english"
        )
        with patch.object(
            services, "tool_web_search",
            return_value="Gagal mencari di internet setelah mencoba beberapa backend: DDGSException",
        ) as search, patch.object(
            services.requests, "get", side_effect=fake_get
        ) as api_get, patch.object(
            services, "tool_baca_url",
            return_value="Gagal membaca halaman: ConnectionError",
        ):
            evidence = services._research_public_biography(query, max_pages=8)

        self.assertEqual(search.call_count, 5)
        # The two search APIs are followed by one full-article parse request for
        # Wikipedia when the direct HTML reader cannot download its page.
        self.assertEqual(api_get.call_count, 3)
        self.assertTrue(any(
            call.args[0] == "https://en.wikipedia.org/w/api.php"
            and call.kwargs["params"].get("action") == "parse"
            for call in api_get.call_args_list
        ))
        self.assertIn("SOURCE: English Wikipedia — Naruto Uzumaki", evidence)
        self.assertIn("https://en.wikipedia.org/wiki/Naruto_Uzumaki", evidence)
        self.assertIn("SOURCE: Naruto Wiki (Fandom) — Naruto Uzumaki", evidence)
        self.assertIn("https://naruto.fandom.com/wiki/Naruto_Uzumaki", evidence)
        for call in api_get.call_args_list:
            self.assertFalse(call.kwargs["allow_redirects"])
            self.assertIn("SIFO-Super-Chat/1.0", call.kwargs["headers"]["User-Agent"])
            self.assertEqual(call.kwargs["params"]["format"], "json")

    def test_biography_quality_gate_and_tool_artifact_cleanup(self):
        self.assertTrue(services._biography_answer_needs_expansion("A short paragraph."))
        self.assertFalse(services._biography_answer_needs_expansion(
            "# Biography\n\nLead paragraph.\n\n"
            "## Background\nText.\n\n## Early life\nText.\n\n"
            "## Career\nText.\n\n## Discography\nText.\n\n"
            "## Style\nText.\n\n## Influence\nText.\n\n## Legacy\nText.\n"
            + "## At a glance\n\n| Field | Details |\n| --- | --- |\n| Full name | Verified full name |\n| Born | Verified date and place |\n| Nationality | Verified nationality |\n| Occupation | Verified professional roles |\n| Known for | Verified major contribution |\n"
            + ("Documented detail " * 420)
        ))
        self.assertEqual(
            services._clean_model_response_artifacts(
                "Answer text. </parameter> </function> </tool_call>"
            ),
            "Answer text.",
        )

    def test_biography_quality_gate_requires_a_consistent_markdown_table(self):
        valid_article = (
            "# Ayumi Hamasaki\n\nA researched introduction.\n\n"
            + "## At a glance\n\n| Field | Details |\n| --- | --- |\n| Full name | Verified full name |\n| Born | Verified date and place |\n| Nationality | Verified nationality |\n| Occupation | Verified professional roles |\n| Known for | Verified major contribution |\n"
            + "\n## Background\n" + ("Supported background. " * 410)
            + "\n## Early life\nDetails.\n## Career\nDetails."
            + "\n## Works\nDetails.\n## Style\nDetails."
            + "\n## Influence\nDetails.\n## Legacy\nDetails."
        )
        self.assertFalse(services._biography_answer_needs_expansion(valid_article))

        malformed_article = valid_article.replace(
            "| --- | --- |\n",
            "",
        ).replace(
            "| Born | Verified date and place |",
            "| | Born | Verified date and place |",
        )
        self.assertTrue(services._biography_answer_needs_expansion(malformed_article))

        pseudo_table_article = valid_article.replace(
            "| Field | Details |\n| --- | --- |\n| Full name | Verified full name |\n"
            "| Born | Verified date and place |\n| Nationality | Verified nationality |",
            "Detail; Information\nFull name; Verified full name\n"
            "Born; Verified date and place\nNationality; Verified nationality",
        )
        self.assertTrue(services._biography_answer_needs_expansion(pseudo_table_article))

    def test_rejects_heading_only_biography_repair(self):
        original = "Ayumi Hamasaki is a Japanese singer-songwriter."
        self.assertEqual(
            services._select_biography_repair(original, "## Ay"),
            original,
        )

    def test_accepts_only_complete_longer_biography_repair(self):
        original = "A short biography."
        complete = (
            "# Ayumi Hamasaki\n\nA researched lead.\n\n"
            "## Background\nDetails.\n\n"
            "## Early life\nDetails.\n\n"
            "## Career\nDetails.\n\n"
            "## Discography\nDetails.\n\n"
            "## Music\nDetails.\n\n"
            "## Influence\nDetails.\n\n"
            "## Legacy\n"
            + "## At a glance\n\n| Field | Details |\n| --- | --- |\n| Full name | Verified full name |\n| Born | Verified date and place |\n| Nationality | Verified nationality |\n| Occupation | Verified professional roles |\n| Known for | Verified major contribution |\n"
            + ("Documented facts. " * 420)
        )
        cleaned_complete = services._clean_model_response_artifacts(complete)
        self.assertEqual(services._select_biography_repair(original, complete), cleaned_complete)
        self.assertEqual(services._select_biography_repair(cleaned_complete, original), cleaned_complete)


    def test_empty_response_retry_preserves_biography_sources_and_disables_tools(self):
        messages = [
            {"role": "system", "content": "WEB RESEARCH EVIDENCE: English Wikipedia source."},
            {"role": "user", "content": "Who is Utada Hikaru?"},
        ]
        retry_messages = services._empty_response_retry_messages(
            messages, has_biography_evidence=True
        )
        with patch.object(services, "chat_llm", return_value={
            "content": "# Utada Hikaru\n\nA sourced biography.",
            "tool_calls": [],
        }) as chat:
            response = services._retry_empty_chat_completion(
                retry_messages, has_biography_evidence=True
            )
        self.assertIn("English Wikipedia source", chat.call_args.args[0][0]["content"])
        self.assertEqual(chat.call_args.kwargs["tools"], [])
        self.assertNotIn("max_tokens", chat.call_args.kwargs)
        self.assertEqual(response["content"], "# Utada Hikaru\n\nA sourced biography.")
        self.assertEqual(retry_messages[-2]["content"], "Who is Utada Hikaru?")

    def test_biography_retry_without_research_is_transparent_and_bounded(self):
        retry_messages = services._empty_response_retry_messages(
            [{"role": "user", "content": "Who is Utada Hikaru?"}],
            has_biography_evidence=False,
            biography_requested=True,
        )
        instruction = retry_messages[-1]["content"]
        self.assertIn("screened SIFO saved-memory context", instruction)
        self.assertIn("do not claim current source verification", instruction)
        self.assertIn("rather than inventing dates", instruction)
        self.assertNotIn("1000–1800 words", instruction)

        with patch.object(services, "chat_llm", return_value={
            "content": "Live source verification is currently unavailable.",
            "tool_calls": [],
        }) as chat:
            response = services._retry_empty_chat_completion(
                retry_messages,
                has_biography_evidence=False,
                biography_requested=True,
            )
        self.assertNotIn("max_tokens", chat.call_args.kwargs)
        self.assertEqual(response["content"], "Live source verification is currently unavailable.")


    def test_empty_response_retry_rejects_another_blank_completion(self):
        retry_messages = services._empty_response_retry_messages(
            [{"role": "user", "content": "Who is Utada Hikaru?"}],
            has_biography_evidence=True,
        )
        for content in ("  ", "</tool_call>"):
            with self.subTest(content=content), patch.object(
                services, "chat_llm", return_value={
                    "content": content, "tool_calls": [],
                }
            ):
                with self.assertRaises(services.EmptyAssistantResponseError):
                    services._retry_empty_chat_completion(
                        retry_messages, has_biography_evidence=True
                    )

    def test_biography_without_strong_saved_memory_uses_compact_source_route(self):
        query = "Who is Utada Hikaru?"
        evidence = "RESEARCH EVIDENCE FOR THE REQUESTED PUBLIC BIOGRAPHY\nEnglish Wikipedia: verified source."
        expected = {"jawaban": "A concise sourced biography.", "otak": "litellm:lfm3-nothink"}

        with patch.object(services, "konfig_aktif", return_value=("litellm", "lfm3-nothink")), \
             patch.object(services, "_retrieve_saved_chat_history", return_value=[]) as memory, \
             patch("brain_app.chat_memory.build_context", return_value=""), \
             patch("brain_app.chat_memory.should_prefer_local", return_value=False), \
             patch.object(services, "_research_public_biography", return_value=evidence) as research, \
             patch.object(
                 services, "_run_explicit_biography_research", return_value=expected
             ) as synthesis, \
             patch.object(services.agent_skills, "plan_opencode_skill_workflow") as skill_plan, \
             patch.object(services, "chat_llm") as generic_chat:
            result = services.proses_chat_ai(
                query,
                response_language="en",
                chat_owner_id=7,
            )

        self.assertEqual(result, expected)
        memory.assert_called_once_with(query, 7, None)
        research.assert_called_once_with(query, max_pages=12)
        synthesis.assert_called_once()
        self.assertEqual(
            synthesis.call_args.args,
            (query, evidence, "litellm", "lfm3-nothink", "en"),
        )
        self.assertEqual(synthesis.call_args.kwargs["previous_summary"], "")
        self.assertEqual(synthesis.call_args.kwargs["summary_through_message_id"], 0)
        self.assertIsNone(synthesis.call_args.kwargs["progress_callback"])
        self.assertEqual(synthesis.call_args.kwargs["progress_language"], "en")
        skill_plan.assert_not_called()
        generic_chat.assert_not_called()


    def test_bare_listyo_name_forces_fresh_web_research_before_saved_answer_reuse(self):
        query = "listio sigit prabowo"
        evidence = (
            "RESEARCH EVIDENCE FOR THE REQUESTED PUBLIC BIOGRAPHY\n"
            "SOURCE: English Wikipedia — Listyo Sigit Prabowo\n"
            "URL: https://en.wikipedia.org/wiki/Listyo_Sigit_Prabowo\n"
            "Full English Wikipedia text."
        )
        expected = {
            "jawaban": "# Listyo Sigit Prabowo\n\nA valid test response.",
            "otak": "ollama:lfm3-nothink:latest",
        }
        with patch.object(
            services, "konfig_aktif",
            return_value=("ollama", "lfm3-nothink:latest"),
        ), patch.object(
            services, "_research_public_biography", return_value=evidence
        ) as research, patch.object(
            services, "_run_explicit_biography_research", return_value=expected
        ) as synthesis, patch.object(
            services, "_retrieve_saved_chat_history"
        ) as memory:
            result = services.proses_chat_ai(
                query, response_language="id", chat_owner_id=99
            )

        self.assertEqual(result, expected)
        research.assert_called_once_with(query, max_pages=12)
        synthesis.assert_called_once()
        self.assertEqual(
            synthesis.call_args.args,
            (query, evidence, "ollama", "lfm3-nothink:latest", "id"),
        )
        self.assertEqual(synthesis.call_args.kwargs["previous_summary"], "")
        self.assertEqual(synthesis.call_args.kwargs["summary_through_message_id"], 0)
        self.assertIsNone(synthesis.call_args.kwargs["progress_callback"])
        self.assertEqual(synthesis.call_args.kwargs["progress_language"], "id")
        memory.assert_not_called()

    def test_naruto_alias_targets_canonical_english_sources(self):
        self.assertEqual(
            services._public_biography_subject(
                "who is uzumaki naruto ? please check it in wikipedia , wikia, etc in english"
            ),
            "uzumaki naruto",
        )
        queries = services._public_biography_search_queries("uzumaki naruto")
        self.assertEqual(len(queries), 5)
        self.assertIn('"Naruto Uzumaki"', queries[0])
        self.assertIn("site:en.wikipedia.org/wiki", queries[0])
        self.assertIn("naruto.fandom.com/wiki/Naruto_Uzumaki", queries[1])
        self.assertIn("naruto-official.com", queries[2])
        self.assertIn("Masashi Kishimoto", queries[3])
        self.assertIn("site:grokipedia.com", queries[4])

    def test_explicit_source_biography_uses_multi_pass_uncapped_synthesis(self):
        evidence = (
            "RESEARCH EVIDENCE FOR THE REQUESTED PUBLIC BIOGRAPHY\n"
            "SOURCE: Naruto Uzumaki - English Wikipedia\n"
            "URL: https://en.wikipedia.org/wiki/Naruto_Uzumaki\n"
            "Naruto Uzumaki is the fictional protagonist of the manga series Naruto.\n\n"
            "---\n\n"
            "SOURCE: Naruto Uzumaki - Naruto Wiki\n"
            "URL: https://naruto.fandom.com/wiki/Naruto_Uzumaki\n"
            "Naruto is a shinobi from Konohagakure."
        )
        answer = (
            "# Naruto Uzumaki\n\n"
            "Naruto Uzumaki is the central character of the manga series "
            "[Naruto](https://en.wikipedia.org/wiki/Naruto_Uzumaki).\n\n"
            "## At a glance\n\n"
            "| Field | Details |\n| --- | --- |\n"
            "| Subject | Naruto Uzumaki |\n"
            "| Type | Fictional character |\n"
            "| Creator | Masashi Kishimoto |\n"
            "| Original series | Naruto |\n"
            "| Role | Protagonist |\n\n"
            "## Creation and publication\nSupported publication details.\n\n"
            "## Character and story\nThe article explains Naruto's narrative role.\n\n"
            "## Character development\nSupported character details.\n\n"
            "## References\n"
            "[English Wikipedia](https://en.wikipedia.org/wiki/Naruto_Uzumaki)."
        )
        with patch.object(services, "konfig_aktif", return_value=("ollama", "lfm3-nothink:latest")), \
             patch.object(services, "_research_public_biography", return_value=evidence) as research, \
             patch.object(services, "chat_llm", return_value={"content": answer, "tool_calls": []}) as chat, \
             patch.object(services, "_try_offline_local_chat") as offline, \
             patch.object(services, "force_ollama_vulkan", return_value=False), \
             patch.object(services.agent_skills, "plan_opencode_skill_workflow") as skill_plan, \
             patch.object(services, "_retrieve_saved_chat_history") as memory:
            result = services.proses_chat_ai(
                "Who is Uzumaki Naruto? Please check Wikipedia and Wikia in English.",
                response_language="en",
                chat_owner_id=7,
            )

        research.assert_called_once_with(
            "Who is Uzumaki Naruto? Please check Wikipedia and Wikia in English.",
            max_pages=12,
        )
        chat.assert_not_called()
        self.assertTrue(result.get("source_display_only"))
        self.assertIn("https://naruto.fandom.com/wiki/Naruto_Uzumaki", result["jawaban"])
        self.assertIn("Only extracted text/API data was received", result["jawaban"])
        self.assertNotIn("Naruto is a shinobi from Konohagakure.", result["jawaban"])
        self.assertIn("Naruto Uzumaki", result["jawaban"])
        self.assertFalse(result.get("source_fallback", False))
        offline.assert_not_called()
        skill_plan.assert_not_called()
        memory.assert_not_called()

    def test_reasoning_limit_is_not_shown_as_a_research_status_answer(self):
        evidence = (
            "RESEARCH EVIDENCE FOR THE REQUESTED PUBLIC BIOGRAPHY\n\n---\n\n"
            "SOURCE: Naruto Uzumaki - English Wikipedia\n"
            "URL: https://en.wikipedia.org/wiki/Naruto_Uzumaki\n"
            "Naruto Uzumaki is the protagonist of the Naruto manga series.\n\n---\n\n"
            "SOURCE: Naruto Uzumaki - Naruto Wiki\n"
            "URL: https://naruto.fandom.com/wiki/Naruto_Uzumaki\n"
            "Naruto is a shinobi from Konohagakure.\n\n---\n\n"
            "SOURCE: Naruto official franchise site\n"
            "URL: https://naruto-official.com/en\n"
            "Official character information."
        )
        with patch.object(services, "konfig_aktif", return_value=("ollama", "lfm3-nothink:latest")), \
             patch.object(services, "_research_public_biography", return_value=evidence), \
             patch.object(services, "chat_llm", return_value={
                 "content": "Maaf, proses penalaran terlalu panjang. Coba pertanyaan yang lebih sederhana.",
                 "tool_calls": [],
             }) as chat, \
             patch.object(services, "_try_offline_local_chat", return_value=None), \
             patch.object(services, "force_ollama_vulkan", return_value=False):
            result = services.proses_chat_ai(
                "Who is Uzumaki Naruto? Check Wikipedia and Wikia in English.",
                response_language="en",
            )

        chat.assert_not_called()
        self.assertTrue(result.get("source_display_only"))
        self.assertNotIn("research brief", result["jawaban"].lower())
        self.assertNotIn("ai synthesis", result["jawaban"].lower())
        self.assertNotIn("penalaran terlalu panjang", result["jawaban"].lower())
        self.assertIn("# uzumaki naruto", result["jawaban"].lower())
        self.assertNotIn("selected chat model", result["jawaban"].lower())

    def test_final_model_retries_research_brief_and_accepts_only_a_cited_article(self):
        source_url = "https://en.wikipedia.org/wiki/Listyo_Sigit_Prabowo"
        brief = (
            "# Research brief: Listyo Sigit Prabowo\n\n"
            "The selected chat model returned an empty response.\n\n"
            "## At a glance\n\n"
            "| Field | Details |\n| --- | --- |\n"
            "| Subject | Listyo Sigit Prabowo |\n"
            "| Pages | 6 |\n"
            "| AI synthesis | Not completed |\n\n"
            "## Retrieved evidence\nSource snippets.\n\n"
            "## Source quality and use\nSource classifications.\n\n"
            "## Research limitations\nResearch limitations.\n\n"
            "## References\n[Wikipedia](https://en.wikipedia.org/wiki/Listyo_Sigit_Prabowo)."
        )
        article = (
            "# Listyo Sigit Prabowo\n\n"
            "Listyo Sigit Prabowo is the subject of this source-grounded biography. "
            f"[English Wikipedia]({source_url}).\n\n"
            "## At a glance\n\n"
            "| Field | Details |\n| --- | --- |\n"
            "| Name | Listyo Sigit Prabowo |\n"
            "| Country | Indonesia |\n"
            "| Institution | Indonesian National Police |\n"
            "| Subject type | Public official |\n\n"
            "## Background and education\nVerified facts are summarized with citations.\n\n"
            "## Police career\nThe documented career chronology is described here.\n\n"
            "## National leadership\nThe public office and related timeline are explained.\n\n"
            "## Public record\nConfirmed public statements and documented reporting are distinguished.\n\n"
            "## References\n"
            f"[English Wikipedia]({source_url})."
        )
        messages = [{"role": "system", "content": "Write a sourced biography."}]
        validator = lambda value: services._biography_final_article_is_valid(
            value, source_urls=[source_url]
        )
        self.assertFalse(validator(brief))
        self.assertTrue(validator(article))

        with patch.object(
            services, "chat_llm",
            side_effect=[
                {"content": brief, "tool_calls": []},
                {"content": article, "tool_calls": []},
            ],
        ) as chat, patch.object(
            services, "force_ollama_vulkan", return_value=False
        ):
            result = services._call_biography_research_model(
                messages, [("ollama", "lfm3-nothink:latest")],
                answer_validator=validator,
            )
        self.assertEqual(chat.call_count, 2)
        self.assertEqual(result["answer"], article)
        self.assertIn("RECOVERY", chat.call_args_list[1].args[0][-1]["content"])

    def test_empty_biography_completion_retries_selected_model_before_fallback(self):
        query = "Who is Uzumaki Naruto? Check Wikipedia and Wikia in English."
        evidence = (
            "RESEARCH EVIDENCE FOR THE REQUESTED PUBLIC BIOGRAPHY\n"
            "SOURCE: English Wikipedia\n"
            "URL: https://en.wikipedia.org/wiki/Naruto_Uzumaki\n"
            "Naruto Uzumaki is the fictional protagonist of the Naruto manga series.\n\n"
            "---\n\n"
            "SOURCE: Naruto Official Site\n"
            "URL: https://naruto-official.com/en\n"
            "Official franchise information."
        )
        article = (
            "# Naruto Uzumaki\n\n"
            "Naruto Uzumaki is the central character of the Naruto franchise. "
            "[English Wikipedia](https://en.wikipedia.org/wiki/Naruto_Uzumaki).\n\n"
            "## At a glance\n\n"
            "| Field | Details |\n| --- | --- |\n"
            "| Subject | Naruto Uzumaki |\n"
            "| Type | Fictional character |\n"
            "| Creator | Supported by the source excerpts |\n"
            "| Series | Naruto |\n"
            "| Role | Protagonist |\n"
            "| Reference | Official franchise site |\n\n"
            "## Creation and publication\nSupported source-based details.\n\n"
            "## Role in the story\nSupported source-based details.\n\n"
            "## Character development\nSupported source-based details.\n\n"
            "## Adaptations and continuity\nSupported source-based details.\n\n"
            "## References\n[English Wikipedia](https://en.wikipedia.org/wiki/Naruto_Uzumaki)."
        )
        with patch.object(
            services, "konfig_aktif",
            return_value=("ollama", "lfm3-nothink:latest"),
        ), patch.object(
            services, "_research_public_biography", return_value=evidence
        ), patch.object(
            services, "chat_llm",
            side_effect=[
                services.EmptyAssistantResponseError("empty first completion"),
                {"content": "Evidence ledger: Naruto is the series protagonist. Source: https://en.wikipedia.org/wiki/Naruto_Uzumaki", "tool_calls": []},
                {"content": article, "tool_calls": []},
            ],
        ) as chat, patch.object(
            services, "_try_offline_local_chat"
        ) as offline, patch.object(
            services, "force_ollama_vulkan", return_value=False
        ):
            result = services.proses_chat_ai(
                query, response_language="en", chat_owner_id=7
            )

        chat.assert_not_called()
        self.assertTrue(result.get("source_display_only"))
        self.assertIn("Only extracted text/API data was received", result["jawaban"])
        self.assertNotIn("Naruto Uzumaki is the fictional protagonist", result["jawaban"])
        self.assertNotIn("Official franchise information.", result["jawaban"])
        self.assertFalse(result.get("source_fallback", False))
        self.assertEqual(result["research_batches"], 1)
        offline.assert_not_called()

    def test_missing_biography_sources_returns_honest_message_without_model_call(self):
        query = "Who is Uzumaki Naruto?"
        with patch.object(services, "konfig_aktif", return_value=("ollama", "lfm3-nothink:latest")), \
             patch.object(services, "_retrieve_saved_chat_history", return_value=[]), \
             patch("brain_app.chat_memory.build_context", return_value=""), \
             patch("brain_app.chat_memory.should_prefer_local", return_value=False), \
             patch.object(services, "_research_public_biography", return_value="") as research, \
             patch.object(services, "chat_llm") as chat, \
             patch.object(services, "_try_offline_local_chat") as offline:
            result = services.proses_chat_ai(
                query,
                response_language="en",
            )

        research.assert_called_once_with(query, max_pages=12)
        self.assertNotIn("source_fallback", result)
        self.assertTrue(result["source_verification_unavailable"])
        self.assertNotIn("Research brief", result["jawaban"])
        self.assertIn("could not retrieve usable English Wikipedia", result["jawaban"])
        self.assertNotIn("Naruto is", result["jawaban"])
        chat.assert_not_called()
        offline.assert_not_called()



    def test_complete_source_fallback_formats_wikipedia_sections_and_exact_source_images(self):
        evidence = (
            "SOURCE: Ahrie Sonta Nasution - Wikipedia bahasa Indonesia\n"
            "URL: https://id.wikipedia.org/wiki/Ahrie_Sonta_Nasution\n"
            "SOURCE IMAGES (use only these exact URLs; never invent image URLs):\n"
            "• Ahrie Sonta | https://upload.wikimedia.org/wikipedia/commons/f/f2/Ahrie_Sonta.jpg\n\n"
            "Ahrie Sonta Nasution Ahrie pada tahun 2018 Kepala Divisi Hukum. "
            "Kehidupan awal dan pendidikan Ahrie lahir di Bandung. "
            "Karier Ahrie bertugas di Jawa Barat. "
            "Kontroversi Artikel utama: Peristiwa penyadapan Indonesia 2026. "
            "Referensi ↑ Sumber pertama. ↑ Sumber kedua."
        )
        answer = services._biography_complete_source_fallback(
            evidence, "Who is Ahrie Sonta Nasution?", "id"
        )
        self.assertIn("![Ahrie Sonta](https://upload.wikimedia.org/wikipedia/commons/f/f2/Ahrie_Sonta.jpg)", answer)
        self.assertIn("#### Kehidupan awal dan pendidikan", answer)
        self.assertIn("#### Karier", answer)
        self.assertIn("#### Kontroversi", answer)
        self.assertIn("#### Referensi", answer)
        self.assertIn("1. Sumber pertama.", answer)
        self.assertIn("2. Sumber kedua.", answer)
        self.assertIn("Ahrie lahir di Bandung.", answer)

    def test_synthesis_failure_shows_complete_source_pages_not_internal_status(self):
        evidence = (
            "SOURCE: English Wikipedia — Listyo Sigit Prabowo\n"
            "URL: https://en.wikipedia.org/wiki/Listyo_Sigit_Prabowo\n"
            + ("FULL-WIKIPEDIA-CONTENT " * 500)
            + "WIKIPEDIA-END-MARKER\n\n---\n\n"
            "SOURCE: Wikipedia bahasa Indonesia — Listyo Sigit Prabowo\n"
            "URL: https://id.wikipedia.org/wiki/Listyo_Sigit_Prabowo\n"
            + ("FULL-INDONESIAN-CONTENT " * 300)
            + "INDONESIAN-END-MARKER"
        )
        with patch.object(
            services, "konfig_aktif", return_value=("ollama", "lfm3-nothink:latest")
        ), patch.object(
            services, "_research_public_biography", return_value=evidence
        ), patch.object(
            services, "_biography_model_candidates",
            return_value=[("ollama", "lfm3-nothink:latest")],
        ), patch.object(
            services, "chat_llm", side_effect=RuntimeError("model unavailable")
        ) as chat, patch.object(
            services, "force_ollama_vulkan", return_value=False
        ):
            result = services.proses_chat_ai(
                "Who is Listio Sigit Prabowo? Check Wikipedia.",
                response_language="en",
            )
        answer = result["jawaban"]
        chat.assert_not_called()
        self.assertTrue(result.get("source_display_only"))
        self.assertIn("# Listyo Sigit Prabowo", answer)
        self.assertIn("Only extracted text/API data was received", answer)
        self.assertNotIn("FULL-WIKIPEDIA-CONTENT", answer)
        self.assertNotIn("WIKIPEDIA-END-MARKER", answer)
        self.assertNotIn("FULL-INDONESIAN-CONTENT", answer)
        self.assertNotIn("INDONESIAN-END-MARKER", answer)
        self.assertIn("https://en.wikipedia.org/wiki/Listyo_Sigit_Prabowo", answer)
        self.assertIn("https://id.wikipedia.org/wiki/Listyo_Sigit_Prabowo", answer)
        self.assertNotIn("Research brief", answer)
        self.assertNotIn("EmptyAssistantResponseError", answer)
        self.assertNotIn("model unavailable", answer)
        self.assertNotIn("selected chat model", answer.lower())

    def test_full_source_fallback_is_saved_without_permanent_7z_archive(self):
        import json

        evidence_text = (
            "SOURCE: English Wikipedia — Listyo Sigit Prabowo\n"
            "URL: https://en.wikipedia.org/wiki/Listyo_Sigit_Prabowo\n"
            "Complete source text retained for SQLite persistence."
        )
        evidence = services.BiographyResearchEvidence(
            evidence_text,
            archive_bytes=b"temporary-7z-bytes",
            sources=[{
                "title": "English Wikipedia — Listyo Sigit Prabowo",
                "url": "https://en.wikipedia.org/wiki/Listyo_Sigit_Prabowo",
                "source_class": "English Wikipedia — secondary reference",
                "downloaded": True,
                "html_bytes": 128,
                "content_type": "text/html; charset=utf-8",
                "archive_member": "sources/001-wikipedia.html",
            }],
        )

        def register_preview(_archive, sources, owner_id):
            self.assertEqual(owner_id, 77)
            sources[0]["source_token"] = "P" * 32
            return 1

        with patch.object(
            services, "_biography_model_candidates",
            return_value=[("ollama", "lfm3-nothink:latest")],
        ), patch.object(
            services, "_call_biography_research_model",
            side_effect=services.EmptyAssistantResponseError("empty model output"),
        ), patch.object(
            services, "_register_web_research_sources", side_effect=register_preview
        ), patch(
            "brain_app.git_orchestration.record_web_research",
            return_value={"research_id": "research-1", "stored_in": "sqlite-git-orchestration"},
        ) as persist:
            result = services._run_explicit_biography_research(
                "Who is Listyo Sigit Prabowo?",
                evidence,
                "ollama",
                "lfm3-nothink:latest",
                "en",
                source_owner_id=77,
            )
        self.assertIn("[[SIFO_WEB_SOURCE_PAGE:" + ("P" * 32), result["jawaban"])
        self.assertNotIn("Complete source text retained", result["jawaban"])
        self.assertTrue(result["belajar"]["ok"])
        self.assertEqual(persist.call_count, 1)
        self.assertIn("https://en.wikipedia.org/wiki/Listyo_Sigit_Prabowo", persist.call_args.kwargs["body"])
        self.assertNotIn("[[SIFO_WEB_SOURCE_PAGE:", persist.call_args.kwargs["body"])
        self.assertNotIn("P" * 32, persist.call_args.kwargs["body"])
        self.assertNotIn("source_token", json.dumps(persist.call_args.kwargs["sources"]))
        self.assertIsNone(persist.call_args.kwargs["archive_bytes"])

    def test_biography_prompt_rejects_identity_mixups_and_unsupported_claims(self):
        prompt = services._chat_system_prompt("en")
        self.assertIn("never mistake a related person's name", prompt)
        self.assertIn("omit unsupported claims", prompt)
        self.assertIn("neutral encyclopedic structure", prompt)
        self.assertIn("exactly two columns", prompt)
        self.assertIn("same number of cells", prompt)


    def test_temporary_7z_source_preview_preserves_original_html_bytes_and_owner_scope(self):
        import json
        import subprocess
        import tempfile
        from pathlib import Path

        original_html = (
            b'<!doctype html>\r\n<html lang="en"><head><title>Wikipedia</title></head>'
            b'<body><main><h1>Original Wikipedia bytes</h1>'
            b'<p>Do not normalize spaces  or alter punctuation.</p></main></body></html>\r\n'
        )

        def fake_extract(command, **kwargs):
            output_dir = Path(next(item[2:] for item in command if item.startswith("-o")))
            source_dir = output_dir / "sources"
            source_dir.mkdir(parents=True, exist_ok=True)
            (source_dir / "001-wikipedia.html").write_bytes(original_html)
            manifest = {
                "archive_format": "7z",
                "sources": [{
                    "index": 1,
                    "title": "Wikipedia",
                    "url": "https://en.wikipedia.org/wiki/Example",
                    "downloaded": True,
                    "content_type": "text/html; charset=utf-8",
                    "encoding": "utf-8",
                    "archive_member": "sources/001-wikipedia.html",
                }],
            }
            (source_dir / "manifest.json").write_text(
                json.dumps(manifest), encoding="utf-8"
            )
            return subprocess.CompletedProcess(command, 0, "", "")

        with tempfile.TemporaryDirectory() as temp_dir:
            sources = [{
                "title": "Wikipedia",
                "url": "https://en.wikipedia.org/wiki/Example",
                "content_type": "text/html; charset=utf-8",
                "encoding": "utf-8",
                "downloaded": True,
                "html_bytes": len(original_html),
            }]
            with patch.object(services, "_WEB_SOURCE_CACHE_DIR", Path(temp_dir)):
                with patch.object(services.shutil, "which", return_value="/usr/bin/7z"):
                    with patch.object(services.subprocess, "run", side_effect=fake_extract):
                        registered = services._register_web_research_sources(
                            b"verified-7z-test-fixture", sources, owner_id=71
                        )

                self.assertEqual(registered, 1)
                token = sources[0]["source_token"]
                self.assertRegex(token, r"^[A-Za-z0-9_-]{24,64}$")
                owner_copy = services.get_cached_web_research_source(token, 71)
                self.assertIsNotNone(owner_copy)
                self.assertEqual(owner_copy["html_bytes"], original_html)
                self.assertEqual(
                    owner_copy["sha256"],
                    services.hashlib.sha256(original_html).hexdigest(),
                )
                self.assertIsNone(services.get_cached_web_research_source(token, 72))

    def test_original_source_markers_keep_one_separator_per_site_without_copying_or_rewriting_pages(self):
        raw_a = b"<html><body>ORIGINAL-A-DO-NOT-REWRITE</body></html>"
        raw_b = b"<html><body>ORIGINAL-B-DO-NOT-REWRITE</body></html>"
        sources = [
            {
                "title": "English Wikipedia",
                "url": "https://en.wikipedia.org/wiki/Example",
                "downloaded": True,
                "html_bytes": len(raw_a),
                "source_token": "A" * 32,
            },
            {
                "title": "Official site",
                "url": "https://example.org/article",
                "downloaded": True,
                "html_bytes": len(raw_b),
                "source_token": "B" * 32,
            },
        ]

        answer = services._render_original_web_source_markers(
            "Example", sources, language="en"
        )

        self.assertEqual(answer.count("[[SIFO_WEB_SOURCE_PAGE:"), 2)
        self.assertEqual(answer.count("---"), 2)
        self.assertIn("Original source pages", answer)
        self.assertIn("inserted directly into this same AI chat message", answer)
        self.assertNotIn("panel", answer.lower())
        self.assertNotIn("ORIGINAL-A-DO-NOT-REWRITE", answer)
        self.assertNotIn("ORIGINAL-B-DO-NOT-REWRITE", answer)


    def test_mediawiki_api_fallback_builds_complete_article_html_without_truncation(self):
        import json

        article_fragment = (
            '<div class="mw-parser-output">'
            '<p>WIKIPEDIA-ARTICLE-START This paragraph must remain exactly present.</p>'
            '<table class="infobox"><tr><th>Born</th><td>Complete date</td></tr></table>'
            '<figure><img src="//upload.wikimedia.org/example.jpg" alt="Article image">'
            '<figcaption>Original caption text</figcaption></figure>'
            '<h2>Career</h2><p>WIKIPEDIA-ARTICLE-END</p>'
            '</div>'
        )
        payload = {"parse": {
            "title": "Example Article",
            "displaytitle": "Example Article",
            "revid": 12345,
            "text": article_fragment,
        }}
        response = Mock()
        response.status_code = 200
        response.content = json.dumps(payload).encode("utf-8")
        response.json.return_value = payload
        response.raise_for_status.return_value = None
        response.close.return_value = None

        with patch.object(services.requests, "get", return_value=response) as get:
            page = services._fetch_mediawiki_full_article(
                "https://en.wikipedia.org/wiki/Example_Article"
            )

        self.assertIsNotNone(page)
        self.assertTrue(page["downloaded"])
        self.assertEqual(page["source_representation"], "mediawiki-api-full-article")
        self.assertFalse(page["raw_html_original"])
        self.assertEqual(page["source_revision_id"], 12345)
        self.assertEqual(page["url"], "https://en.wikipedia.org/wiki/Example_Article")
        preview = page["html_bytes"].decode("utf-8")
        self.assertIn(article_fragment, preview)
        self.assertIn("WIKIPEDIA-ARTICLE-START", preview)
        self.assertIn("WIKIPEDIA-ARTICLE-END", preview)
        self.assertIn('<table class="infobox">', preview)
        self.assertIn("Original caption text", preview)
        self.assertIn("upload.wikimedia.org/example.jpg", preview)
        self.assertIn("mediawiki.skinning.content", preview)
        self.assertIn("WIKIPEDIA-ARTICLE-END", page["text"])
        self.assertEqual(get.call_args.kwargs["params"]["action"], "parse")
        self.assertEqual(get.call_args.kwargs["params"]["prop"], "text|displaytitle|revid")

    def test_generic_chat_source_panels_use_complete_wikipedia_api_when_raw_html_fails(self):
        page = {
            "title": "Example Article",
            "url": "https://en.wikipedia.org/wiki/Example_Article",
            "content_type": "text/html; charset=utf-8",
            "encoding": "utf-8",
            "html_bytes": b"<!doctype html><html><body>FULL-WIKI-ARTICLE</body></html>",
            "text": "FULL-WIKI-ARTICLE",
            "formatted_text": "FULL-WIKI-ARTICLE",
            "source_representation": "mediawiki-api-full-article",
            "raw_html_original": False,
            "source_revision_id": 12345,
        }

        def register(archive, sources, owner_id):
            self.assertEqual(archive, b"verified-7z-bytes")
            self.assertEqual(owner_id, 17)
            self.assertEqual(sources[0]["source_representation"], "mediawiki-api-full-article")
            sources[0]["source_token"] = "W" * 32
            return 1

        with patch.object(
            services, "tool_baca_url",
            return_value={"html_bytes": b"", "text": "", "downloaded": False},
        ), patch.object(
            services, "_fetch_mediawiki_full_article", return_value=page
        ) as wiki_fallback, patch.object(
            services, "_create_biography_7z_archive", return_value=b"verified-7z-bytes"
        ) as create_archive, patch.object(
            services, "_register_web_research_sources", side_effect=register
        ) as register_preview:
            answer = services._append_original_web_source_panels(
                "A short answer.",
                "Who is Example? Check Wikipedia.",
                [{
                    "title": "Example Article",
                    "url": "https://en.wikipedia.org/wiki/Example_Article",
                    "source_class": "English Wikipedia — secondary reference",
                }],
                owner_id=17,
                language="en",
            )

        wiki_fallback.assert_called_once_with("https://en.wikipedia.org/wiki/Example_Article")
        create_archive.assert_called_once()
        register_preview.assert_called_once()
        self.assertIn("[[SIFO_WEB_SOURCE_PAGE:", answer)
        self.assertIn("|mediawiki-api-article]]", answer)


    def test_only_original_html_bytes_are_counted_as_full_downloads(self):
        html_source = {
            "title": "HTML source",
            "url": "https://example.org/html",
            "html_bytes": b"<html><body>full</body></html>",
            "text": "extract",
            "content_type": "text/html",
            "downloaded": True,
        }
        api_source = {
            "title": "API extraction",
            "url": "https://en.wikipedia.org/wiki/Example",
            "html_bytes": b"",
            "text": "API extract only",
            "text_available": True,
            "content_type": "application/json",
            "downloaded": False,
        }
        rendered = services._render_original_web_source_markers(
            "Example", [html_source, api_source], language="en"
        )
        self.assertIn("API data was received", rendered)
        self.assertIn("https://en.wikipedia.org/wiki/Example", rendered)
        self.assertNotIn("[[SIFO_WEB_SOURCE_PAGE:", rendered)

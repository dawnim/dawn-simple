package web

import (
	"context"
	"encoding/json"
	"encoding/xml"
	"fmt"
	"net/http/httptest"
	"strings"
	"testing"

	"github.com/dawnim/dawn-server/support/customer"
	"github.com/dawnim/dawn-simple/app/models"
	"golang.org/x/net/html"
)

func TestForumPublicHTML(t *testing.T) {
	a := newCommunityTestApp(t)
	writer, err := a.Customer.Register(context.Background(), customer.Session{}, "forum-author", "123456", "Private author")
	if err != nil {
		t.Fatal(err)
	}
	reader, err := a.Customer.Register(context.Background(), customer.Session{}, "forum-reader", "123456", "Reader")
	if err != nil {
		t.Fatal(err)
	}
	rows := make([]models.Moment, 12)
	for i := range rows {
		rows[i] = models.Moment{UserID: writer.User.ID, Board: "help", Format: "post", Title: fmt.Sprintf("Topic %02d", i+1), Content: "## Public heading\n\n**Readable** text", Images: "[]", IsAnonymous: true}
	}
	if err := a.DB.Create(&rows).Error; err != nil {
		t.Fatal(err)
	}
	post := rows[11]
	topic := fmt.Sprintf("/moments/%d", post.ID)
	replies := make([]models.MomentComment, 11)
	for i := range replies {
		replies[i] = models.MomentComment{MomentID: post.ID, UserID: reader.User.ID, Content: fmt.Sprintf("Reply %02d", i+1)}
	}
	if err := a.DB.Create(&replies).Error; err != nil {
		t.Fatal(err)
	}
	target := fmt.Sprint(replies[10].ID)
	handler, err := a.Handler()
	if err != nil {
		t.Fatal(err)
	}
	get := func(status int, path string, token ...string) *httptest.ResponseRecorder {
		t.Helper()
		req := httptest.NewRequest("GET", path, nil)
		if len(token) > 0 {
			req.Header.Set("Authorization", "Bearer "+token[0])
		}
		w := httptest.NewRecorder()
		handler.ServeHTTP(w, req)
		if w.Code != status {
			t.Fatalf("%s: HTTP %d, want %d: %.500s", path, w.Code, status, w.Body.String())
		}
		return w
	}
	for _, tc := range []struct {
		path         string
		want, absent []string
	}{
		{"/", []string{`href="` + topic + `"`, `href="/?page=2"`, "Topic 12"}, []string{"Topic 01", "Private author", "data-manage"}},
		{"/?board=help&page=2", []string{"Topic 01", `href="/?board=help"`, `rel="canonical" href="http://localhost:5123/?board=help&amp;page=2"`}, []string{"Topic 12"}},
		{topic, []string{"Topic 12 · Dawn", "<strong>Readable</strong>", "<h2>Public heading</h2>", "匿名用户", "Reply 01", `href="` + topic + `?page=2"`}, []string{"Reply 11", "Private author", writer.User.UniqueID, `data-manage`}},
		{topic + "?page=2", []string{"Reply 11", `id="comment-` + target + `"`}, []string{"Reply 01"}},
		{"/?author=" + writer.User.UniqueID, []string{`name="robots" content="noindex"`}, []string{"Topic 12"}},
		{"/?sort_by=hot", []string{`name="robots" content="noindex"`, "Topic 12"}, nil},
		{"/?query=abc", []string{`name="robots" content="noindex"`, "没有找到相关主题"}, nil},
	} {
		body := get(200, tc.path).Body.String()
		for _, want := range tc.want {
			if !strings.Contains(body, want) {
				t.Errorf("%s missing %q", tc.path, want)
			}
		}
		for _, bad := range tc.absent {
			if strings.Contains(body, bad) {
				t.Errorf("%s contains %q", tc.path, bad)
			}
		}
	}
	own := get(200, "/?author="+writer.User.UniqueID, writer.Token)
	if !strings.Contains(own.Body.String(), "Topic 12") || !strings.Contains(own.Body.String(), "data-manage") || !strings.Contains(own.Header().Get("Cache-Control"), "private") {
		t.Fatal("author cannot privately manage own anonymous posts")
	}
	if got := get(301, "/moments?board=help").Header().Get("Location"); got != "/?board=help" {
		t.Fatal(got)
	}
	if got := get(302, topic+"?comment_id="+target).Header().Get("Location"); got != topic+"?page=2#comment-"+target {
		t.Fatal(got)
	}
	if got := get(302, "/?board=help&page=99").Header().Get("Location"); got != "/?board=help&page=2" {
		t.Fatal(got)
	}
	source, err := html.Parse(get(200, topic+"?page=2").Body)
	if err != nil {
		t.Fatal(err)
	}
	var schema struct {
		Type           string `json:"@type"`
		Headline, Text string
		Author         struct{ Name string }
		Comment        []struct{ Text, URL string }
	}
	for n := range source.Descendants() {
		if n.Data == "script" && n.FirstChild != nil && strings.Contains(n.FirstChild.Data, "DiscussionForumPosting") {
			if err := json.Unmarshal([]byte(n.FirstChild.Data), &schema); err != nil {
				t.Fatal(err)
			}
		}
	}
	if schema.Type != "DiscussionForumPosting" || schema.Headline != post.Title || schema.Author.Name != "匿名用户" || !strings.Contains(schema.Text, "Readable text") || len(schema.Comment) != 1 || schema.Comment[0].Text != "Reply 11" || !strings.HasSuffix(schema.Comment[0].URL, "?page=2#comment-"+target) {
		t.Fatalf("unexpected JSON-LD: %+v", schema)
	}
	if !strings.Contains(get(200, "/robots.txt").Body.String(), "Sitemap: http://localhost:5123/sitemap.xml") {
		t.Fatal("sitemap missing from robots")
	}
	var sitemap struct {
		XMLName xml.Name
		URLs    []string `xml:"url>loc"`
	}
	if err := xml.Unmarshal(get(200, "/sitemap.xml").Body.Bytes(), &sitemap); err != nil || sitemap.XMLName.Local != "urlset" || len(sitemap.URLs) != 17 {
		t.Fatalf("unexpected sitemap %+v %v", sitemap, err)
	}
	if err := a.DB.Delete(&post).Error; err != nil {
		t.Fatal(err)
	}
	if strings.Contains(get(404, topic).Body.String(), post.Title) || strings.Contains(get(200, "/sitemap.xml").Body.String(), topic+"</loc>") {
		t.Fatal("deleted post still public")
	}
	get(404, "/moments/missing")
}

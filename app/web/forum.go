package web

import (
	"bytes"
	"cmp"
	"encoding/json"
	"encoding/xml"
	"errors"
	"fmt"
	"html/template"
	"maps"
	"net/url"
	"slices"
	"strconv"
	"strings"
	"time"

	"github.com/dawnim/dawn-server/app/admin"
	"github.com/dawnim/dawn-server/app/admin/response"
	"github.com/dawnim/dawn-simple/app/momentcontent"
	"github.com/gin-gonic/gin"
	"github.com/prismgo/framework/config"
	"github.com/prismgo/framework/route"
	"gorm.io/gorm"
)

var forumBoards = map[string]string{"general": "自由交流", "help": "问题求助", "showcase": "作品分享", "ai": "AI趣闻"}

type forumPost struct {
	momentView
	Body               template.HTML
	Excerpt, ImagePath string
	Gallery            []uint
}
type forumReply struct {
	commentView
	Body      template.HTML
	ImagePath string
}
type sitePage struct {
	View, Title, Heading, Description, Canonical string
	NoIndex                                      bool
	Post                                         *forumPost
	Rows                                         []forumPost
	Replies                                      []forumReply
	Schema                                       map[string]any
	Prev, Next                                   string
	Pages                                        []int
	Page                                         int
	URL                                          func(int) string
	Error                                        string
}

func renderSite(c *gin.Context, status int, page sitePage) {
	var html bytes.Buffer
	if err := siteTemplate.ExecuteTemplate(&html, "index.html", page); err != nil {
		_ = c.Error(err)
		c.Status(500)
		return
	}
	c.Header("Cache-Control", "private, no-cache")
	c.Data(status, "text/html; charset=utf-8", html.Bytes())
}

func registerForum(a *admin.App) {
	origin := strings.TrimRight(config.GetString("app.url", "http://localhost:5123"), "/")
	route.Get("/moments", func(c *gin.Context) {
		c.Redirect(301, (&url.URL{Path: "/", RawQuery: c.Request.URL.RawQuery}).String())
	})
	page := func(c *gin.Context) {
		db := a.DB.WithContext(c.Request.Context())
		number, _ := response.Page(c)
		const size = response.DefaultPageSize
		path := c.Request.URL.Path
		params := url.Values{}
		heading := cmp.Or(forumBoards[c.Query("board")], "网友动态")
		p := sitePage{View: "moments", Title: heading + " · Dawn", Heading: heading, Description: "黎明社区 · " + heading, Page: number}
		for _, key := range []string{"board", "query", "author", "sort_by"} {
			if value := c.Query(key); value != "" && path == "/" {
				params.Set(key, value)
			}
		}
		if params.Get("sort_by") == "created_at" {
			params.Del("sort_by")
		}
		p.NoIndex = params.Has("query") || params.Has("author") || params.Has("sort_by")
		p.URL = func(n int) string {
			if n > 1 {
				params.Set("page", strconv.Itoa(n))
			} else {
				params.Del("page")
			}
			return (&url.URL{Path: path, RawQuery: params.Encode()}).String()
		}
		var rows []momentView
		var replies []commentView
		var total int64
		var err error
		detail := path != "/"
		if detail {
			var id uint64
			id, err = strconv.ParseUint(c.Param("id"), 10, 63)
			if err != nil || id == 0 {
				err = gorm.ErrRecordNotFound
			} else {
				var row momentView
				row, err = getMoment(a, c, uint(id))
				if err == nil {
					path = fmt.Sprintf("/moments/%d", id)
					rows = []momentView{row}
					replies, total, p.Page, err = listComments(db, row.ID, number, size, c.Query("comment_id"))
				}
			}
		} else if board := params.Get("board"); board != "" && forumBoards[board] == "" {
			err = gorm.ErrRecordNotFound
		} else {
			rows, total, err = listMoments(a, c, number, size)
		}
		if errors.Is(err, gorm.ErrRecordNotFound) {
			p.Error, p.Title, p.NoIndex = "内容不存在或已删除", "内容不存在或已删除 · Dawn", true
			renderSite(c, 404, p)
			return
		}
		if err != nil {
			response.Report(c, err)
			return
		}
		last := max(1, int((total+size-1)/size))
		if p.Page > last {
			c.Redirect(302, p.URL(last))
			return
		}
		if target := c.Query("comment_id"); detail && target != "" {
			c.Redirect(302, p.URL(p.Page)+"#comment-"+url.PathEscape(target))
			return
		}
		p.Canonical = origin + p.URL(p.Page)
		if p.Page > 1 {
			p.Prev = p.URL(p.Page - 1)
		}
		if p.Page < last {
			p.Next = p.URL(p.Page + 1)
		}
		if last > 1 {
			for _, n := range []int{1, p.Page - 2, p.Page - 1, p.Page, p.Page + 1, p.Page + 2, last} {
				if n >= 1 && n <= last && !slices.Contains(p.Pages, n) {
					p.Pages = append(p.Pages, n)
				}
			}
		}
		for _, row := range rows {
			post := forumPost{momentView: row, ImagePath: fmt.Sprintf("/api/moments/%d/images", row.ID)}
			body, plain, err := momentcontent.PublicBody(row.Content, post.ImagePath, row.ImageNames)
			if err != nil {
				response.Report(c, err)
				return
			}
			text := []rune(plain)
			post.Excerpt = string(text[:min(140, len(text))])
			post.Title = cmp.Or(row.Title, string(text[:min(60, len(text))]), heading)
			if row.Images != "" {
				if err := json.Unmarshal([]byte(row.Images), &post.Gallery); err != nil {
					response.Report(c, err)
					return
				}
			}
			if !detail {
				p.Rows = append(p.Rows, post)
				continue
			}
			post.Body = body
			post.Gallery = slices.DeleteFunc(post.Gallery, func(id uint) bool { _, inline := row.ImageNames[id]; return inline })
			p.Post = &post
			p.Title, p.Description = post.Title+" · Dawn", cmp.Or(post.Excerpt, post.Title)
			p.Schema = map[string]any{
				"@context": "https://schema.org", "@type": "DiscussionForumPosting", "url": origin + path,
				"headline": post.Title, "text": plain, "commentCount": total,
				"author":        map[string]string{"@type": "Person", "name": cmp.Or(row.Nickname, row.UniqueID)},
				"datePublished": time.UnixMilli(row.CreatedAt).UTC().Format(time.RFC3339),
			}
		}
		var comments []map[string]any
		for _, row := range replies {
			reply := forumReply{commentView: row, ImagePath: fmt.Sprintf("/api/moments/%d/comments/%d/images", row.MomentID, row.ID)}
			body, plain, err := momentcontent.PublicBody(row.Content, reply.ImagePath, row.ImageNames)
			if err != nil {
				response.Report(c, err)
				return
			}
			reply.Body = body
			p.Replies = append(p.Replies, reply)
			comments = append(comments, map[string]any{
				"@type": "Comment", "text": plain, "url": fmt.Sprintf("%s#comment-%d", p.Canonical, row.ID),
				"author":        map[string]string{"@type": "Person", "name": cmp.Or(row.Nickname, row.UniqueID)},
				"datePublished": time.UnixMilli(row.CreatedAt).UTC().Format(time.RFC3339),
			})
		}
		if len(comments) > 0 {
			p.Schema["comment"] = comments
		}
		if p.Page > 1 {
			p.Title = fmt.Sprintf("%s · %d", p.Title, p.Page)
		}
		renderSite(c, 200, p)
	}
	route.Get("/", page)
	route.Get("/moments/{id}", page)
	route.Get("/robots.txt", func(c *gin.Context) { c.String(200, "User-agent: *\nDisallow:\nSitemap: %s/sitemap.xml\n", origin) })
	route.Get("/sitemap.xml", func(c *gin.Context) {
		size := 50000 - 1 - len(forumBoards)
		query := momentQuery(a.DB.WithContext(c.Request.Context()))
		var count int64
		if err := query.Session(&gorm.Session{}).Count(&count).Error; err != nil {
			response.Report(c, err)
			return
		}
		type entry struct {
			Loc string `xml:"loc"`
		}
		doc := struct {
			XMLName xml.Name
			NS      string  `xml:"xmlns,attr"`
			URLs    []entry `xml:"url"`
			Maps    []entry `xml:"sitemap"`
		}{NS: "http://www.sitemaps.org/schemas/sitemap/0.9"}
		last := max(1, (int(count)+size-1)/size)
		n, _ := response.Page(c)
		if last > 1 && !c.Request.URL.Query().Has("page") {
			doc.XMLName.Local = "sitemapindex"
			for i := 1; i <= last; i++ {
				doc.Maps = append(doc.Maps, entry{fmt.Sprintf("%s/sitemap.xml?page=%d", origin, i)})
			}
		} else {
			if n > last {
				c.Status(404)
				return
			}
			doc.XMLName.Local = "urlset"
			if n == 1 {
				doc.URLs = append(doc.URLs, entry{origin + "/"})
				for _, board := range slices.Sorted(maps.Keys(forumBoards)) {
					doc.URLs = append(doc.URLs, entry{origin + "/?board=" + board})
				}
			}
			var ids []uint
			if err := query.Select("moments.id").Order("moments.id").Offset((n-1)*size).Limit(size).Pluck("moments.id", &ids).Error; err != nil {
				response.Report(c, err)
				return
			}
			for _, id := range ids {
				doc.URLs = append(doc.URLs, entry{fmt.Sprintf("%s/moments/%d", origin, id)})
			}
		}
		c.XML(200, doc)
	})
}

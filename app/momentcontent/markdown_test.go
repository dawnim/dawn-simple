package momentcontent

import (
	"reflect"
	"strings"
	"testing"
)

func TestParseMedia(t *testing.T) {
	tests := []struct {
		text   string
		ids    []uint
		inline bool
	}{
		{"图片 [attachment://3] [attachment://8] [attachment://3]", []uint{3, 8}, true},
		{"`[attachment://3]`\n\n```md\n[attachment://4]\n```\n\n\\[attachment://5]", nil, false},
		{"[attachment://3](https://example.com) ![alt](https://example.com/a.png)", nil, true},
		{"![alt][figure]\n\n[figure]: ./img.png", nil, true},
		{"![test](attachment://3) [upload://3]", nil, true},
		{"<audio src=\"/audio.mp3\"></audio>", nil, true},
		{"MEDIA::video::https://example.com/movie.mp4", nil, true},
	}
	for _, test := range tests {
		media := ParseMedia(test.text)
		if !reflect.DeepEqual(media.IDs, test.ids) || media.Inline != test.inline {
			t.Errorf("ParseMedia(%q) = %#v", test.text, media)
		}
	}
}

func TestPublicBody(t *testing.T) {
	source := "## 标题\n\n**正文** [attachment://3] and `[attachment://3]`\n\n<table><tr><td>单元格</td></tr></table>\n\n<script>unwanted()</script>"
	markup, text, err := PublicBody(source, "/api/moments/2/images", map[uint]string{3: "原图.png"})
	if err != nil {
		t.Fatal(err)
	}
	for _, part := range []string{"<h2>标题</h2>", "<strong>正文</strong>", `src="/api/moments/2/images/3"`, `alt="原图.png"`, "<code>[attachment://3]</code>", "单元格"} {
		if !strings.Contains(string(markup), part) {
			t.Errorf("missing %q in %s", part, markup)
		}
	}
	if strings.Contains(string(markup), "unwanted") || strings.Contains(text, "<strong>") || !strings.Contains(text, "单元格") {
		t.Fatalf("unsafe or unreadable output %s / %s", markup, text)
	}
}

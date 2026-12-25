# {{ site.Params.author }}
{{ .Params.headline }}

{{ .RenderShortcodes }}
{{ with hugo.Data.cv }}
## Experience

**{{ .employer }}** · {{ .tenure }}
{{ range .roles }}
### {{ .title }}
{{ .team }} · {{ .dates }}

{{ .summary }}
{{ range .highlights }}
- {{ . }}
{{ end }}{{ end }}
## Earlier experience
{{ range .earlier }}
### {{ .title }}
{{ .team }} · {{ .dates }}

{{ .summary }}
{{ end }}
## Selected talks & writing
{{ range partial "cv-selected.html" $ }}
- [{{ .Title }}]({{ .Permalink }}) — {{ .Params.location | default "Article" }} · {{ .Date.Format "Jan 2006" }}
{{- end }}

## Skills & expertise
{{ range .skills }}
- **{{ .area }}** — {{ .tools }}
{{- end }}

## Education

**{{ .education }}** · {{ .university }}
{{ end }}

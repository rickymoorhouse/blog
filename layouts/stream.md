# {{ .Title }}

{{ .RawContent }}

{{/* Filter for both posts and micro content */}}
{{ $stream := where .Site.RegularPages "Section" "in" site.Params.MainSections }}
    

{{ range $stream.ByDate.Reverse }}
{{ .Render "list-item" }}
{{ end }}

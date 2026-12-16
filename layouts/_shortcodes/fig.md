{{- $src := "" -}}
{{- if .IsNamedParams -}}{{- $src = .Get "src" -}}{{- else -}}{{- $src = .Get 0 -}}{{- end -}}
{{- with $.Page.Resources.GetMatch $src -}}
{{- $alt := "" -}}
{{- if reflect.IsImageResourceWithMeta . }}{{ with .Meta }}{{ with .Exif }}{{ $alt = .ImageDescription }}{{ end }}{{ end }}{{ end -}}
![{{ $alt | strings.TrimSpace }}]({{ .Permalink }})
{{- end -}}

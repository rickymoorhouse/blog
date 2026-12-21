- {{- .Date.Format "2 Jan 2006" -}}:
{{- with partial "photographs/cover.html" . -}}
  [Photo: {{- $.Title -}}]({{- .Permalink -}})
{{- end -}}

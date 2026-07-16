{{- define "market-research-agent.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" }}
{{- end }}

{{- define "market-research-agent.fullname" -}}
{{- if .Values.fullnameOverride }}
{{- .Values.fullnameOverride | trunc 63 | trimSuffix "-" }}
{{- else }}
{{- market-research-agent := default .Chart.Name .Values.nameOverride }}
{{- if contains market-research-agent .Release.Name }}
{{- .Release.Name | trunc 63 | trimSuffix "-" }}
{{- else }}
{{- printf "%s-%s" .Release.Name market-research-agent | trunc 63 | trimSuffix "-" }}
{{- end }}
{{- end }}
{{- end }}

{{- define "market-research-agent.labels" -}}
helm.sh/chart: {{ include "market-research-agent.name" . }}-{{ .Chart.Version | replace "+" "_" }}
{{ include "market-research-agent.selectorLabels" . }}
{{- if .Chart.AppVersion }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
{{- end }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end }}

{{- define "market-research-agent.selectorLabels" -}}
app.kubernetes.io/name: {{ include "market-research-agent.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end }}
{{- define "market-research-agent.serviceAccountName" -}}
{{- if .Values.serviceAccount.create }}
{{- default (include "market-research-agent.fullname" .) .Values.serviceAccount.name }}
{{- else }}
{{- default "default" .Values.serviceAccount.name }}
{{- end }}
{{- end }}

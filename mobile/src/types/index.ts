export type RequestStatus = 'received' | 'validated' | 'processing' | 'language_detected' | 'transcribed' | 'translated' | 'classified' | 'location_resolved' | 'embedded' | 'deduplicated' | 'processed' | 'enriched' | 'aggregated' | 'completed' | 'review_required' | 'failed';
export type InfrastructureCategory = 'road' | 'water' | 'healthcare' | 'education' | 'sanitation' | 'energy' | 'other';
export interface LocationInput { latitude?: number; longitude?: number; country_code?: string; state?: string; district?: string; village?: string; free_text?: string; }
export interface Upload { upload_id: string; object_key: string; mime_type: string; sha256: string; size_bytes: number; status: string; }
export interface CitizenRequest { id: string; source: 'mobile'; original_text?: string; original_language?: string; translated_text?: string; status: RequestStatus; created_at: string; processed_at?: string; location?: LocationInput; classification?: { infrastructure_type: InfrastructureCategory; problem_type: string }; }
export interface RequestStatusResult { id: string; status: RequestStatus; updated_at: string; latest_step?: string; review_reason?: string; }
export interface Hotspot { id: string; region_name: string; infrastructure_type: InfrastructureCategory; priority_level: string; request_count: number; affected_population: number; demand_intensity: number; priority_score: number; latitude?: number; longitude?: number; }
export interface Overview { total_requests: number; active_hotspots: number; critical_hotspots: number; population_affected: number; data_mode: string; infrastructure_mix: { infrastructure_type: InfrastructureCategory; signal_count: number; share: number }[]; }
export interface Session { accessToken: string; subject: string; roles: string[]; }
export interface MediaDraft { uri: string; mimeType: string; name: string; size?: number; kind: 'image' | 'audio'; }
export interface ReportDraft { id: string; text: string; category?: InfrastructureCategory; language: string; location?: LocationInput; media: MediaDraft[]; updatedAt: string; }

import { useEffect, useRef, useState } from "react";
import { api } from "../api/client";

export default function VideoPage() {
  const [jobs, setJobs] = useState([]);
  const [selectedJob, setSelectedJob] = useState(null);
  const [runFaceId, setRunFaceId] = useState(false);
  const [uploading, setUploading] = useState(false);
  const fileInputRef = useRef(null);
  const pollRef = useRef(null);

  const refreshJobs = () => api.listVideoJobs().then(setJobs).catch(() => {});

  useEffect(() => {
    refreshJobs();
  }, []);

  // Poll any job currently selected + processing
  useEffect(() => {
    clearInterval(pollRef.current);
    if (selectedJob && (selectedJob.status === "queued" || selectedJob.status === "processing")) {
      pollRef.current = setInterval(async () => {
        const updated = await api.getVideoJob(selectedJob.id);
        setSelectedJob(updated);
        if (updated.status === "done" || updated.status === "error") {
          clearInterval(pollRef.current);
          refreshJobs();
        }
      }, 1500);
    }
    return () => clearInterval(pollRef.current);
  }, [selectedJob]);

  const handleUpload = async () => {
    const file = fileInputRef.current?.files?.[0];
    if (!file) return;
    setUploading(true);
    try {
      const formData = new FormData();
      formData.append("file", file);
      formData.append("run_face_id", runFaceId ? "true" : "false");
      const job = await api.uploadVideo(formData);
      setSelectedJob(job);
      refreshJobs();
      fileInputRef.current.value = "";
    } catch (err) {
      alert(`Upload failed: ${err.message}`);
    } finally {
      setUploading(false);
    }
  };

  const summary = selectedJob?.summary_json ? JSON.parse(selectedJob.summary_json) : null;

  return (
    <div className="panel-grid">
      <div className="card">
        <h2>Upload Footage</h2>
        <div className="field">
          <label>Video file (.mp4, .avi, .mov, .mkv, .webm)</label>
          <input type="file" ref={fileInputRef} accept=".mp4,.avi,.mov,.mkv,.webm" />
        </div>
        <div className="field" style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <input
            type="checkbox"
            style={{ width: "auto" }}
            checked={runFaceId}
            onChange={(e) => setRunFaceId(e.target.checked)}
            id="runFaceId"
          />
          <label htmlFor="runFaceId" style={{ margin: 0 }}>
            Also run personnel verification during analysis
          </label>
        </div>
        <button className="btn" onClick={handleUpload} disabled={uploading}>
          {uploading ? "Uploading..." : "Upload & Analyze"}
        </button>

        {selectedJob && (
          <div style={{ marginTop: 24 }}>
            <h3>{selectedJob.original_filename}</h3>
            <div className="progress-bar">
              <div className="progress-bar-fill" style={{ width: `${(selectedJob.progress * 100).toFixed(0)}%` }} />
            </div>
            <p style={{ fontSize: "0.82rem", color: "var(--ivory-dim)" }}>
              Status: <strong>{selectedJob.status}</strong>
              {selectedJob.status === "processing" &&
                ` — ${selectedJob.processed_frames}/${selectedJob.total_frames} frames`}
            </p>
            {selectedJob.error_message && <p style={{ color: "var(--danger)" }}>{selectedJob.error_message}</p>}

            {selectedJob.status === "done" && (
              <>
                <video
                  controls
                  style={{ width: "100%", borderRadius: 8, marginTop: 10 }}
                  src={api.downloadVideoUrl(selectedJob.id)}
                />
                {summary && (
                  <div className="grid grid-3" style={{ marginTop: 14 }}>
                    <div className="stat-card">
                      <div className="stat-label">Max People Seen</div>
                      <div className="stat-value">{summary.max_people_seen}</div>
                    </div>
                    <div className="stat-card" style={{ borderLeftColor: "var(--danger)" }}>
                      <div className="stat-label">Intrusion Events</div>
                      <div className="stat-value">{summary.total_intrusion_events}</div>
                    </div>
                    <div className="stat-card" style={{ borderLeftColor: "var(--warning)" }}>
                      <div className="stat-label">Unverified Faces</div>
                      <div className="stat-value">{summary.total_unverified_events}</div>
                    </div>
                  </div>
                )}
              </>
            )}
          </div>
        )}
      </div>

      <div className="card">
        <h2>Analysis Jobs</h2>
        {jobs.length === 0 && <div className="empty-state">No videos uploaded yet.</div>}
        <table>
          <thead>
            <tr>
              <th>File</th>
              <th>Status</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            {jobs.map((job) => (
              <tr key={job.id}>
                <td>{job.original_filename}</td>
                <td>
                  <span className={`badge ${job.status === "done" ? "online" : job.status === "error" ? "offline" : ""}`}>
                    {job.status}
                  </span>
                </td>
                <td>
                  <button className="btn btn-secondary" onClick={() => setSelectedJob(job)}>
                    View
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>

        {summary?.events?.length > 0 && (
          <>
            <h3 style={{ marginTop: 20 }}>Event Timeline</h3>
            <div className="event-feed">
              {summary.events.slice(0, 30).map((e, i) => (
                <div key={i} className={`event-row ${e.severity}`}>
                  <div style={{ flex: 1 }}>{e.message}</div>
                  <div className="event-meta">t={e.timestamp_s}s</div>
                </div>
              ))}
            </div>
          </>
        )}
      </div>
    </div>
  );
}

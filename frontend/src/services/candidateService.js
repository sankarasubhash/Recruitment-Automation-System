import api from './api';

// Backend wraps every response as { success, message, data }; these helpers return `data`.
const unwrap = (res) => res.data.data;

const candidateService = {
  api,

  registerCandidate: (payload) => api.post('/candidates', payload).then(unwrap),
  getCandidate: (id) => api.get(`/candidates/${id}`).then(unwrap),
  updateCandidate: (id, payload) => api.put(`/candidates/${id}`, payload).then(unwrap),

  // PDF/DOCX upload. FormData needs the multipart header (api.js defaults to JSON)
  // and a longer timeout than the default 10s for bigger files.
  uploadResume: (candidateId, file, onUploadProgress) => {
    const form = new FormData();
    form.append('candidate_id', String(candidateId));
    form.append('file', file);
    return api
      .post('/resumes/upload', form, {
        headers: { 'Content-Type': 'multipart/form-data' },
        timeout: 60000,
        onUploadProgress,
      })
      .then(unwrap);
  },

  getResume: (id) => api.get(`/resumes/${id}`).then(unwrap),
  // Returns a Blob; use URL.createObjectURL(blob) to trigger a browser download.
  downloadResume: (id) =>
    api.get(`/resumes/${id}/download`, { responseType: 'blob', timeout: 60000 }).then((res) => res.data),

  applyForJob: ({ candidateId, jobId, resumeId, coverLetter }) =>
    api
      .post('/applications', {
        candidate_id: candidateId,
        job_id: jobId,
        resume_id: resumeId ?? null,
        cover_letter: coverLetter ?? null,
      })
      .then(unwrap),
  listApplications: (params) => api.get('/applications', { params }).then(unwrap),
};

export default candidateService;

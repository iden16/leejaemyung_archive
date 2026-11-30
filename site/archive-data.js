/* Shared public-record boundary for home, exploration and detail pages. */
window.ArchiveData = {
  policies: {president: 'https://www.president.go.kr/copyright-policy', korea: 'https://www.korea.kr/guide/copyRight.do', gyeonggi: 'https://www.kogl.or.kr/info/licenseType1.do'},
  patterns: {
    president: /^https:\/\/www\.president\.go\.kr\/(briefings|speeches|social-media|photos\/president|videos)\/[a-zA-Z0-9]+$/,
    korea: /^https:\/\/www\.korea\.kr\/news\/policyNewsView\.do\?newsId=\d+$/,
    gyeonggi: /^https:\/\/gnews\.gg\.go\.kr\/news\/news_detail\.do\?number=\d{18}C\d{3}&s_code=C\d{3}$/,
  },
  async load() {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 45000);
    try {
      const response = await fetch('data/archive.json', {cache:'no-cache', signal:controller.signal});
      if (!response.ok) throw new Error('archive request failed');
      return await response.json();
    } finally {
      clearTimeout(timer);
    }
  },
  valid(item, data) {
    if (!item || typeof item !== 'object' || item.sourceState === 'restricted') return false;
    const preserved = data?.version === 2 && item.archived === true && /^[a-f0-9]{64}$/.test(item.archiveHash);
    const unexpired = data?.version === 1 && Date.parse(item.validUntil) > Date.now();
    return Object.hasOwn(this.policies, item.source) && typeof item.title === 'string' && typeof item.publisher === 'string' && /^[a-f0-9]{16}$/.test(item.id) && /^\d{4}-\d{2}-\d{2}$/.test(item.date) && this.patterns[item.source].test(item.url) && item.policyUrl === this.policies[item.source] && (preserved || unexpired);
  },
};

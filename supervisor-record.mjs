// Offline formatter for a public fictional N20 review. No network or storage.
export function supervisorRecord(review, {legacy = false} = {}) {
  const {step, code, fictional, result, response, guidance, practiceUrl} = review
  const link = /^https:\/\/metasequence-tools\.mw99999\.workers\.dev\/practice\/n20\/[012]\/[01]$/
  const clean = value => typeof value === 'string' && value.trim() && !/[|\r\n]/.test(value)
  if (step !== 'review' || code !== 'n20' || fictional !== true || !clean(practiceUrl) ||
      !link.test(practiceUrl) || !clean(result) || !clean(response) ||
      !Array.isArray(guidance) || !guidance.every(clean)) throw Error('Incomplete fictional review')
  const owners = guidance.filter(s => s.startsWith('Responsible lead — '))
  const evidence = guidance.filter(s => s.startsWith('Fictional evidence · '))
  const actions = guidance.filter(s => /^\d+\. /.test(s))
  const conditions = actions.filter(s => /repeat the (?:stop )?test|before restarting|before adding access|tested limits/i.test(s))
  if (owners.length !== 1 || evidence.length !== 1 || actions.length < 3 ||
      !actions.every((line, i) => line.startsWith((i+1)+'. ')) || !conditions.length)
    throw Error('Missing owner, evidence, actions or restart checks')
  return [legacy ? result : 'MetaSequence — ' + result, response, owners[0], actions.join(' '), conditions.join(' '), evidence[0], practiceUrl].join(' | ')
}

import { translate } from './index';

describe('translation resources', () => {
  it('uses the chosen language and safely falls back to English', () => {
    expect(translate('hi', 'reportIssue')).toBe('विकास समस्या दर्ज करें');
    expect(translate('bn', 'reportIssue')).toBe('Report a development issue');
  });
});

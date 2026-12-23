import {test, expect} from '@playwright/test'

test('changing the password ends the local session and returns to login', async ({page}) => {
    const payload = Buffer.from(JSON.stringify({
        sub: '2024000001',
        exp: Math.floor(Date.now() / 1000) + 3600,
        'http://schemas.microsoft.com/ws/2008/06/identity/claims/role': 'Member',
    })).toString('base64url')
    await page.addInitScript(token => {
        if (sessionStorage.getItem('seeded')) return
        sessionStorage.setItem('seeded', '1')
        localStorage.setItem('accessToken', token)
        localStorage.setItem('refreshToken', 'refresh')
        localStorage.setItem('UserId', '2024000001')
    }, `header.${payload}.signature`)
    const ok = (data: unknown) => ({json: {code: 200, errorCode: 0, message: 'ok', data}})
    await page.route('**/User/data', route => route.fulfill(ok({
        userId: '2024000001', userName: '测试同学', academy: '', politicalLandscape: '群众', gender: '男',
        className: '计算机2401', phoneNum: '13800000000', joinTime: '2024-09-01T00:00:00Z', identity: 'Member', eMail: null,
    })))
    await page.route('**/Info/**', route => route.fulfill(ok([])))
    await page.route('**/Auth/change-password', route => route.fulfill(ok(true)))
    await page.goto('/Centre/PersonalData')
    await page.getByRole('button', {name: '修改密码'}).click()
    await page.getByPlaceholder('当前使用的密码').fill('OldPassword1')
    await page.getByPlaceholder('至少 6 位字符').fill('NewPassword1')
    await page.getByPlaceholder('再次输入新密码').fill('NewPassword1')
    await page.getByRole('button', {name: '确认修改'}).click()
    await expect(page).toHaveURL(/\/login$/)
    expect(await page.evaluate(() => localStorage.getItem('accessToken'))).toBeNull()
    expect(await page.evaluate(() => localStorage.getItem('refreshToken'))).toBeNull()
})

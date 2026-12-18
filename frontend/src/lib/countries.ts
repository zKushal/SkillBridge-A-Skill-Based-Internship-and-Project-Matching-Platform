export interface CountryData {
  name: string;
  code: string;
  flag: string;
  dialCode: string;
  minDigits: number;
  maxDigits: number;
  prefixes?: string[];
  example?: string;
}

export const COUNTRIES: CountryData[] = [
  { name: "Afghanistan", code: "AF", flag: "🇦🇫", dialCode: "+93", minDigits: 9, maxDigits: 9 },
  { name: "Albania", code: "AL", flag: "🇦🇱", dialCode: "+355", minDigits: 9, maxDigits: 9 },
  { name: "Algeria", code: "DZ", flag: "🇩🇿", dialCode: "+213", minDigits: 9, maxDigits: 9 },
  { name: "Andorra", code: "AD", flag: "🇦🇩", dialCode: "+376", minDigits: 6, maxDigits: 9 },
  { name: "Angola", code: "AO", flag: "🇦🇴", dialCode: "+244", minDigits: 9, maxDigits: 9 },
  { name: "Antigua and Barbuda", code: "AG", flag: "🇦🇬", dialCode: "+1-268", minDigits: 7, maxDigits: 7 },
  { name: "Argentina", code: "AR", flag: "🇦🇷", dialCode: "+54", minDigits: 10, maxDigits: 10 },
  { name: "Armenia", code: "AM", flag: "🇦🇲", dialCode: "+374", minDigits: 8, maxDigits: 8 },
  { name: "Australia", code: "AU", flag: "🇦🇺", dialCode: "+61", minDigits: 9, maxDigits: 9 },
  { name: "Austria", code: "AT", flag: "🇦🇹", dialCode: "+43", minDigits: 10, maxDigits: 11 },
  { name: "Azerbaijan", code: "AZ", flag: "🇦🇿", dialCode: "+994", minDigits: 9, maxDigits: 9 },
  { name: "Bahamas", code: "BS", flag: "🇧🇸", dialCode: "+1-242", minDigits: 7, maxDigits: 7 },
  { name: "Bahrain", code: "BH", flag: "🇧🇭", dialCode: "+973", minDigits: 8, maxDigits: 8 },
  { name: "Bangladesh", code: "BD", flag: "🇧🇩", dialCode: "+880", minDigits: 10, maxDigits: 10 },
  { name: "Barbados", code: "BB", flag: "🇧🇧", dialCode: "+1-246", minDigits: 7, maxDigits: 7 },
  { name: "Belarus", code: "BY", flag: "🇧🇾", dialCode: "+375", minDigits: 9, maxDigits: 9 },
  { name: "Belgium", code: "BE", flag: "🇧🇪", dialCode: "+32", minDigits: 9, maxDigits: 9 },
  { name: "Belize", code: "BZ", flag: "🇧🇿", dialCode: "+501", minDigits: 7, maxDigits: 7 },
  { name: "Benin", code: "BJ", flag: "🇧🇯", dialCode: "+229", minDigits: 8, maxDigits: 8 },
  { name: "Bhutan", code: "BT", flag: "🇧🇹", dialCode: "+975", minDigits: 8, maxDigits: 8 },
  { name: "Bolivia", code: "BO", flag: "🇧🇴", dialCode: "+591", minDigits: 8, maxDigits: 8 },
  { name: "Bosnia and Herzegovina", code: "BA", flag: "🇧🇦", dialCode: "+387", minDigits: 8, maxDigits: 8 },
  { name: "Botswana", code: "BW", flag: "🇧🇼", dialCode: "+267", minDigits: 8, maxDigits: 8 },
  { name: "Brazil", code: "BR", flag: "🇧🇷", dialCode: "+55", minDigits: 10, maxDigits: 11 },
  { name: "Brunei", code: "BN", flag: "🇧🇳", dialCode: "+673", minDigits: 7, maxDigits: 7 },
  { name: "Bulgaria", code: "BG", flag: "🇧🇬", dialCode: "+359", minDigits: 9, maxDigits: 9 },
  { name: "Burkina Faso", code: "BF", flag: "🇧🇫", dialCode: "+226", minDigits: 8, maxDigits: 8 },
  { name: "Burundi", code: "BI", flag: "🇧🇮", dialCode: "+257", minDigits: 8, maxDigits: 8 },
  { name: "Cabo Verde", code: "CV", flag: "🇨🇻", dialCode: "+238", minDigits: 7, maxDigits: 7 },
  { name: "Cambodia", code: "KH", flag: "🇰🇭", dialCode: "+855", minDigits: 8, maxDigits: 9 },
  { name: "Cameroon", code: "CM", flag: "🇨🇲", dialCode: "+237", minDigits: 9, maxDigits: 9 },
  { name: "Canada", code: "CA", flag: "🇨🇦", dialCode: "+1", minDigits: 10, maxDigits: 10 },
  { name: "Central African Republic", code: "CF", flag: "🇨🇫", dialCode: "+236", minDigits: 8, maxDigits: 8 },
  { name: "Chad", code: "TD", flag: "🇹🇩", dialCode: "+235", minDigits: 8, maxDigits: 8 },
  { name: "Chile", code: "CL", flag: "🇨🇱", dialCode: "+56", minDigits: 9, maxDigits: 9 },
  { name: "China", code: "CN", flag: "🇨🇳", dialCode: "+86", minDigits: 11, maxDigits: 11 },
  { name: "Colombia", code: "CO", flag: "🇨🇴", dialCode: "+57", minDigits: 10, maxDigits: 10 },
  { name: "Comoros", code: "KM", flag: "🇰🇲", dialCode: "+269", minDigits: 7, maxDigits: 7 },
  { name: "Congo", code: "CG", flag: "🇨🇬", dialCode: "+242", minDigits: 9, maxDigits: 9 },
  { name: "Costa Rica", code: "CR", flag: "🇨🇷", dialCode: "+506", minDigits: 8, maxDigits: 8 },
  { name: "Croatia", code: "HR", flag: "🇭🇷", dialCode: "+385", minDigits: 9, maxDigits: 9 },
  { name: "Cuba", code: "CU", flag: "🇨🇺", dialCode: "+53", minDigits: 8, maxDigits: 8 },
  { name: "Cyprus", code: "CY", flag: "🇨🇾", dialCode: "+357", minDigits: 8, maxDigits: 8 },
  { name: "Czech Republic", code: "CZ", flag: "🇨🇿", dialCode: "+420", minDigits: 9, maxDigits: 9 },
  { name: "Democratic Republic of the Congo", code: "CD", flag: "🇨🇩", dialCode: "+243", minDigits: 9, maxDigits: 9 },
  { name: "Denmark", code: "DK", flag: "🇩🇰", dialCode: "+45", minDigits: 8, maxDigits: 8 },
  { name: "Djibouti", code: "DJ", flag: "🇩🇯", dialCode: "+253", minDigits: 8, maxDigits: 8 },
  { name: "Dominica", code: "DM", flag: "🇩🇲", dialCode: "+1-767", minDigits: 7, maxDigits: 7 },
  { name: "Dominican Republic", code: "DO", flag: "🇩🇴", dialCode: "+1-809", minDigits: 7, maxDigits: 7 },
  { name: "Ecuador", code: "EC", flag: "🇪🇨", dialCode: "+593", minDigits: 9, maxDigits: 9 },
  { name: "Egypt", code: "EG", flag: "🇪🇬", dialCode: "+20", minDigits: 10, maxDigits: 10 },
  { name: "El Salvador", code: "SV", flag: "🇸🇻", dialCode: "+503", minDigits: 8, maxDigits: 8 },
  { name: "Equatorial Guinea", code: "GQ", flag: "🇬🇶", dialCode: "+240", minDigits: 9, maxDigits: 9 },
  { name: "Eritrea", code: "ER", flag: "🇪🇷", dialCode: "+291", minDigits: 7, maxDigits: 7 },
  { name: "Estonia", code: "EE", flag: "🇪🇪", dialCode: "+372", minDigits: 7, maxDigits: 8 },
  { name: "Eswatini", code: "SZ", flag: "🇸🇿", dialCode: "+268", minDigits: 8, maxDigits: 8 },
  { name: "Ethiopia", code: "ET", flag: "🇪🇹", dialCode: "+251", minDigits: 9, maxDigits: 9 },
  { name: "Fiji", code: "FJ", flag: "🇫🇯", dialCode: "+679", minDigits: 7, maxDigits: 7 },
  { name: "Finland", code: "FI", flag: "🇫🇮", dialCode: "+358", minDigits: 9, maxDigits: 10 },
  { name: "France", code: "FR", flag: "🇫🇷", dialCode: "+33", minDigits: 9, maxDigits: 9 },
  { name: "Gabon", code: "GA", flag: "🇬🇦", dialCode: "+241", minDigits: 7, maxDigits: 8 },
  { name: "Gambia", code: "GM", flag: "🇬🇲", dialCode: "+220", minDigits: 7, maxDigits: 7 },
  { name: "Georgia", code: "GE", flag: "🇬🇪", dialCode: "+995", minDigits: 9, maxDigits: 9 },
  { name: "Germany", code: "DE", flag: "🇩🇪", dialCode: "+49", minDigits: 10, maxDigits: 11 },
  { name: "Ghana", code: "GH", flag: "🇬🇭", dialCode: "+233", minDigits: 9, maxDigits: 9 },
  { name: "Greece", code: "GR", flag: "🇬🇷", dialCode: "+30", minDigits: 10, maxDigits: 10 },
  { name: "Grenada", code: "GD", flag: "🇬🇩", dialCode: "+1-473", minDigits: 7, maxDigits: 7 },
  { name: "Guatemala", code: "GT", flag: "🇬🇹", dialCode: "+502", minDigits: 8, maxDigits: 8 },
  { name: "Guinea", code: "GN", flag: "🇬🇳", dialCode: "+224", minDigits: 9, maxDigits: 9 },
  { name: "Guinea-Bissau", code: "GW", flag: "🇬🇼", dialCode: "+245", minDigits: 7, maxDigits: 9 },
  { name: "Guyana", code: "GY", flag: "🇬🇾", dialCode: "+592", minDigits: 7, maxDigits: 7 },
  { name: "Haiti", code: "HT", flag: "🇭🇹", dialCode: "+509", minDigits: 8, maxDigits: 8 },
  { name: "Honduras", code: "HN", flag: "🇭🇳", dialCode: "+504", minDigits: 8, maxDigits: 8 },
  { name: "Hungary", code: "HU", flag: "🇭🇺", dialCode: "+36", minDigits: 9, maxDigits: 9 },
  { name: "Iceland", code: "IS", flag: "🇮🇸", dialCode: "+354", minDigits: 7, maxDigits: 7 },
  { name: "India", code: "IN", flag: "🇮🇳", dialCode: "+91", minDigits: 10, maxDigits: 10 },
  { name: "Indonesia", code: "ID", flag: "🇮🇩", dialCode: "+62", minDigits: 9, maxDigits: 12 },
  { name: "Iran", code: "IR", flag: "🇮🇷", dialCode: "+98", minDigits: 10, maxDigits: 10 },
  { name: "Iraq", code: "IQ", flag: "🇮🇶", dialCode: "+964", minDigits: 10, maxDigits: 10 },
  { name: "Ireland", code: "IE", flag: "🇮🇪", dialCode: "+353", minDigits: 9, maxDigits: 9 },
  { name: "Israel", code: "IL", flag: "🇮🇱", dialCode: "+972", minDigits: 9, maxDigits: 9 },
  { name: "Italy", code: "IT", flag: "🇮🇹", dialCode: "+39", minDigits: 9, maxDigits: 10 },
  { name: "Ivory Coast", code: "CI", flag: "🇨🇮", dialCode: "+225", minDigits: 10, maxDigits: 10 },
  { name: "Jamaica", code: "JM", flag: "🇯🇲", dialCode: "+1-876", minDigits: 7, maxDigits: 7 },
  { name: "Japan", code: "JP", flag: "🇯🇵", dialCode: "+81", minDigits: 10, maxDigits: 10 },
  { name: "Jordan", code: "JO", flag: "🇯🇴", dialCode: "+962", minDigits: 9, maxDigits: 9 },
  { name: "Kazakhstan", code: "KZ", flag: "🇰🇿", dialCode: "+7", minDigits: 10, maxDigits: 10 },
  { name: "Kenya", code: "KE", flag: "🇰🇪", dialCode: "+254", minDigits: 9, maxDigits: 9 },
  { name: "Kiribati", code: "KI", flag: "🇰🇮", dialCode: "+686", minDigits: 5, maxDigits: 8 },
  { name: "Kuwait", code: "KW", flag: "🇰🇼", dialCode: "+965", minDigits: 8, maxDigits: 8 },
  { name: "Kyrgyzstan", code: "KG", flag: "🇰🇬", dialCode: "+996", minDigits: 9, maxDigits: 9 },
  { name: "Laos", code: "LA", flag: "🇱🇦", dialCode: "+856", minDigits: 8, maxDigits: 10 },
  { name: "Latvia", code: "LV", flag: "🇱🇻", dialCode: "+371", minDigits: 8, maxDigits: 8 },
  { name: "Lebanon", code: "LB", flag: "🇱🇧", dialCode: "+961", minDigits: 7, maxDigits: 8 },
  { name: "Lesotho", code: "LS", flag: "🇱🇸", dialCode: "+266", minDigits: 8, maxDigits: 8 },
  { name: "Liberia", code: "LR", flag: "🇱🇷", dialCode: "+231", minDigits: 7, maxDigits: 8 },
  { name: "Libya", code: "LY", flag: "🇱🇾", dialCode: "+218", minDigits: 9, maxDigits: 9 },
  { name: "Liechtenstein", code: "LI", flag: "🇱🇮", dialCode: "+423", minDigits: 7, maxDigits: 7 },
  { name: "Lithuania", code: "LT", flag: "🇱🇹", dialCode: "+370", minDigits: 8, maxDigits: 8 },
  { name: "Luxembourg", code: "LU", flag: "🇱🇺", dialCode: "+352", minDigits: 9, maxDigits: 9 },
  { name: "Madagascar", code: "MG", flag: "🇲🇬", dialCode: "+261", minDigits: 9, maxDigits: 9 },
  { name: "Malawi", code: "MW", flag: "🇲🇼", dialCode: "+265", minDigits: 9, maxDigits: 9 },
  { name: "Malaysia", code: "MY", flag: "🇲🇾", dialCode: "+60", minDigits: 9, maxDigits: 10 },
  { name: "Maldives", code: "MV", flag: "🇲🇻", dialCode: "+960", minDigits: 7, maxDigits: 7 },
  { name: "Mali", code: "ML", flag: "🇲🇱", dialCode: "+223", minDigits: 8, maxDigits: 8 },
  { name: "Malta", code: "MT", flag: "🇲🇹", dialCode: "+356", minDigits: 8, maxDigits: 8 },
  { name: "Marshall Islands", code: "MH", flag: "🇲🇭", dialCode: "+692", minDigits: 7, maxDigits: 7 },
  { name: "Mauritania", code: "MR", flag: "🇲🇷", dialCode: "+222", minDigits: 8, maxDigits: 8 },
  { name: "Mauritius", code: "MU", flag: "🇲🇺", dialCode: "+230", minDigits: 8, maxDigits: 8 },
  { name: "Mexico", code: "MX", flag: "🇲🇽", dialCode: "+52", minDigits: 10, maxDigits: 10 },
  { name: "Micronesia", code: "FM", flag: "🇫🇲", dialCode: "+691", minDigits: 7, maxDigits: 7 },
  { name: "Moldova", code: "MD", flag: "🇲🇩", dialCode: "+373", minDigits: 8, maxDigits: 8 },
  { name: "Monaco", code: "MC", flag: "🇲🇨", dialCode: "+377", minDigits: 8, maxDigits: 8 },
  { name: "Mongolia", code: "MN", flag: "🇲🇳", dialCode: "+976", minDigits: 8, maxDigits: 8 },
  { name: "Montenegro", code: "ME", flag: "🇲🇪", dialCode: "+382", minDigits: 8, maxDigits: 8 },
  { name: "Morocco", code: "MA", flag: "🇲🇦", dialCode: "+212", minDigits: 9, maxDigits: 9 },
  { name: "Mozambique", code: "MZ", flag: "🇲🇿", dialCode: "+258", minDigits: 9, maxDigits: 9 },
  { name: "Myanmar", code: "MM", flag: "🇲🇲", dialCode: "+95", minDigits: 8, maxDigits: 10 },
  { name: "Namibia", code: "NA", flag: "🇳🇦", dialCode: "+264", minDigits: 9, maxDigits: 9 },
  { name: "Nauru", code: "NR", flag: "🇳🇷", dialCode: "+674", minDigits: 7, maxDigits: 7 },
  { name: "Nepal", code: "NP", flag: "🇳🇵", dialCode: "+977", minDigits: 10, maxDigits: 10, prefixes: ["98", "97"], example: "9812345678" },
  { name: "Netherlands", code: "NL", flag: "🇳🇱", dialCode: "+31", minDigits: 9, maxDigits: 9 },
  { name: "New Zealand", code: "NZ", flag: "🇳🇿", dialCode: "+64", minDigits: 8, maxDigits: 10 },
  { name: "Nicaragua", code: "NI", flag: "🇳🇮", dialCode: "+505", minDigits: 8, maxDigits: 8 },
  { name: "Niger", code: "NE", flag: "🇳🇪", dialCode: "+227", minDigits: 8, maxDigits: 8 },
  { name: "Nigeria", code: "NG", flag: "🇳🇬", dialCode: "+234", minDigits: 10, maxDigits: 10 },
  { name: "North Korea", code: "KP", flag: "🇰🇵", dialCode: "+850", minDigits: 8, maxDigits: 10 },
  { name: "North Macedonia", code: "MK", flag: "🇲🇰", dialCode: "+389", minDigits: 8, maxDigits: 8 },
  { name: "Norway", code: "NO", flag: "🇳🇴", dialCode: "+47", minDigits: 8, maxDigits: 8 },
  { name: "Oman", code: "OM", flag: "🇴🇲", dialCode: "+968", minDigits: 8, maxDigits: 8 },
  { name: "Pakistan", code: "PK", flag: "🇵🇰", dialCode: "+92", minDigits: 10, maxDigits: 10 },
  { name: "Palau", code: "PW", flag: "🇵🇼", dialCode: "+680", minDigits: 7, maxDigits: 7 },
  { name: "Palestine", code: "PS", flag: "🇵🇸", dialCode: "+970", minDigits: 9, maxDigits: 9 },
  { name: "Panama", code: "PA", flag: "🇵🇦", dialCode: "+507", minDigits: 8, maxDigits: 8 },
  { name: "Papua New Guinea", code: "PG", flag: "🇵🇬", dialCode: "+675", minDigits: 8, maxDigits: 8 },
  { name: "Paraguay", code: "PY", flag: "🇵🇾", dialCode: "+595", minDigits: 9, maxDigits: 9 },
  { name: "Peru", code: "PE", flag: "🇵🇪", dialCode: "+51", minDigits: 9, maxDigits: 9 },
  { name: "Philippines", code: "PH", flag: "🇵🇭", dialCode: "+63", minDigits: 10, maxDigits: 10 },
  { name: "Poland", code: "PL", flag: "🇵🇱", dialCode: "+48", minDigits: 9, maxDigits: 9 },
  { name: "Portugal", code: "PT", flag: "🇵🇹", dialCode: "+351", minDigits: 9, maxDigits: 9 },
  { name: "Qatar", code: "QA", flag: "🇶🇦", dialCode: "+974", minDigits: 8, maxDigits: 8 },
  { name: "Romania", code: "RO", flag: "🇷🇴", dialCode: "+40", minDigits: 9, maxDigits: 9 },
  { name: "Russia", code: "RU", flag: "🇷🇺", dialCode: "+7", minDigits: 10, maxDigits: 10 },
  { name: "Rwanda", code: "RW", flag: "🇷🇼", dialCode: "+250", minDigits: 9, maxDigits: 9 },
  { name: "Saint Kitts and Nevis", code: "KN", flag: "🇰🇳", dialCode: "+1-869", minDigits: 7, maxDigits: 7 },
  { name: "Saint Lucia", code: "LC", flag: "🇱🇨", dialCode: "+1-758", minDigits: 7, maxDigits: 7 },
  { name: "Saint Vincent and the Grenadines", code: "VC", flag: "🇻🇨", dialCode: "+1-784", minDigits: 7, maxDigits: 7 },
  { name: "Samoa", code: "WS", flag: "🇼🇸", dialCode: "+685", minDigits: 5, maxDigits: 7 },
  { name: "San Marino", code: "SM", flag: "🇸🇲", dialCode: "+378", minDigits: 8, maxDigits: 10 },
  { name: "Sao Tome and Principe", code: "ST", flag: "🇸🇹", dialCode: "+239", minDigits: 7, maxDigits: 7 },
  { name: "Saudi Arabia", code: "SA", flag: "🇸🇦", dialCode: "+966", minDigits: 9, maxDigits: 9 },
  { name: "Senegal", code: "SN", flag: "🇸🇳", dialCode: "+221", minDigits: 9, maxDigits: 9 },
  { name: "Serbia", code: "RS", flag: "🇷🇸", dialCode: "+381", minDigits: 8, maxDigits: 9 },
  { name: "Seychelles", code: "SC", flag: "🇸🇨", dialCode: "+248", minDigits: 7, maxDigits: 7 },
  { name: "Sierra Leone", code: "SL", flag: "🇸🇱", dialCode: "+232", minDigits: 8, maxDigits: 8 },
  { name: "Singapore", code: "SG", flag: "🇸🇬", dialCode: "+65", minDigits: 8, maxDigits: 8 },
  { name: "Slovakia", code: "SK", flag: "🇸🇰", dialCode: "+421", minDigits: 9, maxDigits: 9 },
  { name: "Slovenia", code: "SI", flag: "🇸🇮", dialCode: "+386", minDigits: 8, maxDigits: 8 },
  { name: "Solomon Islands", code: "SB", flag: "🇸🇧", dialCode: "+677", minDigits: 5, maxDigits: 7 },
  { name: "Somalia", code: "SO", flag: "🇸🇴", dialCode: "+252", minDigits: 8, maxDigits: 9 },
  { name: "South Africa", code: "ZA", flag: "🇿🇦", dialCode: "+27", minDigits: 9, maxDigits: 9 },
  { name: "South Korea", code: "KR", flag: "🇰🇷", dialCode: "+82", minDigits: 9, maxDigits: 10 },
  { name: "South Sudan", code: "SS", flag: "🇸🇸", dialCode: "+211", minDigits: 9, maxDigits: 9 },
  { name: "Spain", code: "ES", flag: "🇪🇸", dialCode: "+34", minDigits: 9, maxDigits: 9 },
  { name: "Sri Lanka", code: "LK", flag: "🇱🇰", dialCode: "+94", minDigits: 9, maxDigits: 9 },
  { name: "Sudan", code: "SD", flag: "🇸🇩", dialCode: "+249", minDigits: 9, maxDigits: 9 },
  { name: "Suriname", code: "SR", flag: "🇸🇷", dialCode: "+597", minDigits: 6, maxDigits: 7 },
  { name: "Sweden", code: "SE", flag: "🇸🇪", dialCode: "+46", minDigits: 9, maxDigits: 9 },
  { name: "Switzerland", code: "CH", flag: "🇨🇭", dialCode: "+41", minDigits: 9, maxDigits: 9 },
  { name: "Syria", code: "SY", flag: "🇸🇾", dialCode: "+963", minDigits: 9, maxDigits: 9 },
  { name: "Taiwan", code: "TW", flag: "🇹🇼", dialCode: "+886", minDigits: 9, maxDigits: 9 },
  { name: "Tajikistan", code: "TJ", flag: "🇹🇯", dialCode: "+992", minDigits: 9, maxDigits: 9 },
  { name: "Tanzania", code: "TZ", flag: "🇹🇿", dialCode: "+255", minDigits: 9, maxDigits: 9 },
  { name: "Thailand", code: "TH", flag: "🇹🇭", dialCode: "+66", minDigits: 9, maxDigits: 9 },
  { name: "Timor-Leste", code: "TL", flag: "🇹🇱", dialCode: "+670", minDigits: 7, maxDigits: 8 },
  { name: "Togo", code: "TG", flag: "🇹🇬", dialCode: "+228", minDigits: 8, maxDigits: 8 },
  { name: "Tonga", code: "TO", flag: "🇹🇴", dialCode: "+676", minDigits: 5, maxDigits: 7 },
  { name: "Trinidad and Tobago", code: "TT", flag: "🇹🇹", dialCode: "+1-868", minDigits: 7, maxDigits: 7 },
  { name: "Tunisia", code: "TN", flag: "🇹🇳", dialCode: "+216", minDigits: 8, maxDigits: 8 },
  { name: "Turkey", code: "TR", flag: "🇹🇷", dialCode: "+90", minDigits: 10, maxDigits: 10 },
  { name: "Turkmenistan", code: "TM", flag: "🇹🇲", dialCode: "+993", minDigits: 8, maxDigits: 8 },
  { name: "Tuvalu", code: "TV", flag: "🇹🇻", dialCode: "+688", minDigits: 5, maxDigits: 6 },
  { name: "Uganda", code: "UG", flag: "🇺🇬", dialCode: "+256", minDigits: 9, maxDigits: 9 },
  { name: "Ukraine", code: "UA", flag: "🇺🇦", dialCode: "+380", minDigits: 9, maxDigits: 9 },
  { name: "United Arab Emirates", code: "AE", flag: "🇦🇪", dialCode: "+971", minDigits: 9, maxDigits: 9 },
  { name: "United Kingdom", code: "GB", flag: "🇬🇧", dialCode: "+44", minDigits: 10, maxDigits: 10 },
  { name: "United States", code: "US", flag: "🇺🇸", dialCode: "+1", minDigits: 10, maxDigits: 10 },
  { name: "Uruguay", code: "UY", flag: "🇺🇾", dialCode: "+598", minDigits: 8, maxDigits: 8 },
  { name: "Uzbekistan", code: "UZ", flag: "🇺🇿", dialCode: "+998", minDigits: 9, maxDigits: 9 },
  { name: "Vanuatu", code: "VU", flag: "🇻🇺", dialCode: "+678", minDigits: 7, maxDigits: 7 },
  { name: "Vatican City", code: "VA", flag: "🇻🇦", dialCode: "+379", minDigits: 6, maxDigits: 10 },
  { name: "Venezuela", code: "VE", flag: "🇻🇪", dialCode: "+58", minDigits: 10, maxDigits: 10 },
  { name: "Vietnam", code: "VN", flag: "🇻🇳", dialCode: "+84", minDigits: 9, maxDigits: 10 },
  { name: "Yemen", code: "YE", flag: "🇾🇪", dialCode: "+967", minDigits: 9, maxDigits: 9 },
  { name: "Zambia", code: "ZM", flag: "🇿🇲", dialCode: "+260", minDigits: 9, maxDigits: 9 },
  { name: "Zimbabwe", code: "ZW", flag: "🇿🇼", dialCode: "+263", minDigits: 9, maxDigits: 9 },
];

export const DEFAULT_COUNTRY = COUNTRIES.find((c) => c.code === "NP")!;

export function findCountryByName(name?: string | null): CountryData {
  if (!name) return DEFAULT_COUNTRY;
  const normalized = name.trim().toLowerCase();
  return COUNTRIES.find((c) => c.name.toLowerCase() === normalized) || DEFAULT_COUNTRY;
}

export function findCountryByCode(code?: string | null): CountryData {
  if (!code) return DEFAULT_COUNTRY;
  const normalized = code.trim().toUpperCase();
  return COUNTRIES.find((c) => c.code === normalized) || DEFAULT_COUNTRY;
}

// Sort dial codes longest-first so "+1-242" matches before "+1", "+977" before "+97"
const COUNTRIES_BY_DIAL_LENGTH = [...COUNTRIES].sort((a, b) => b.dialCode.length - a.dialCode.length);

export function parsePhoneValue(value?: string | null, fallbackCountryName?: string): { country: CountryData; nationalNumber: string } {
  const raw = (value || "").trim();
  if (!raw) {
    return { country: findCountryByName(fallbackCountryName), nationalNumber: "" };
  }
  if (raw.startsWith("+")) {
    for (const c of COUNTRIES_BY_DIAL_LENGTH) {
      if (raw.startsWith(c.dialCode)) {
        const rest = raw.slice(c.dialCode.length).replace(/\D/g, "");
        return { country: c, nationalNumber: rest.slice(0, c.maxDigits) };
      }
    }
  }
  const digits = raw.replace(/\D/g, "");
  const fallback = findCountryByName(fallbackCountryName);
  return { country: fallback, nationalNumber: digits.slice(0, fallback.maxDigits) };
}

export function formatPhoneValue(dialCode: string, nationalNumber: string): string {
  const digits = nationalNumber.replace(/\D/g, "");
  if (!digits) return "";
  return `${dialCode} ${digits}`;
}

export function validatePhoneNumber(value?: string | null, required = false): string | null {
  const raw = (value || "").trim();
  if (!raw) {
    return required ? "Phone number is required" : null;
  }
  const { country, nationalNumber } = parsePhoneValue(raw);
  if (!nationalNumber) {
    return required ? "Phone number is required" : null;
  }
  if (country.prefixes && country.prefixes.length > 0) {
    const matchesPrefix = country.prefixes.some((p) => nationalNumber.startsWith(p));
    if (!matchesPrefix) {
      return `${country.name} phone numbers must start with ${country.prefixes.join(" or ")}`;
    }
  }
  if (country.minDigits === country.maxDigits) {
    if (nationalNumber.length !== country.minDigits) {
      return `${country.name} phone numbers must be ${country.minDigits} digits`;
    }
  } else if (nationalNumber.length < country.minDigits || nationalNumber.length > country.maxDigits) {
    return `${country.name} phone numbers must be ${country.minDigits}–${country.maxDigits} digits`;
  }
  return null;
}

export function getAdminDivisions(countryName?: string | null): { primary: string; secondary: string } {
  const c = (countryName || "").trim().toLowerCase();
  if (c === "nepal") return { primary: "Province", secondary: "District" };
  if (["united states", "india", "australia", "brazil", "malaysia", "nigeria", "mexico", "germany"].includes(c)) {
    return { primary: "State", secondary: c === "united states" ? "County" : "District" };
  }
  if (c === "canada") return { primary: "Province", secondary: "Region / County" };
  if (c === "united kingdom") return { primary: "Country / Region", secondary: "County / Borough" };
  if (["japan", "south korea"].includes(c)) return { primary: "Prefecture", secondary: "District / Ward" };
  if (c === "switzerland") return { primary: "Canton", secondary: "District" };
  return { primary: "State / Province", secondary: "District / County" };
}

export const NEPAL_PROVINCES: Record<string, string[]> = {
  "Koshi": ["Bhojpur", "Dhankuta", "Ilam", "Jhapa", "Khotang", "Morang", "Okhaldhunga", "Panchthar", "Sankhuwasabha", "Solukhumbu", "Sunsari", "Taplejung", "Terhathum", "Udayapur"],
  "Madhesh": ["Bara", "Dhanusha", "Mahottari", "Parsa", "Rautahat", "Saptari", "Sarlahi", "Siraha"],
  "Bagmati": ["Bhaktapur", "Chitwan", "Dhading", "Dolakha", "Kathmandu", "Kavrepalanchok", "Lalitpur", "Makwanpur", "Nuwakot", "Ramechhap", "Rasuwa", "Sindhuli", "Sindhupalchok"],
  "Gandaki": ["Baglung", "Gorkha", "Kaski", "Lamjung", "Manang", "Mustang", "Myagdi", "Nawalpur", "Parbat", "Syangja", "Tanahun"],
  "Lumbini": ["Arghakhanchi", "Banke", "Bardiya", "Dang", "Eastern Rukum", "Gulmi", "Kapilvastu", "Parasi", "Palpa", "Pyuthan", "Rolpa", "Rupandehi"],
  "Karnali": ["Dailekh", "Dolpa", "Humla", "Jajarkot", "Jumla", "Kalikot", "Mugu", "Salyan", "Surkhet", "Western Rukum"],
  "Sudurpashchim": ["Achham", "Baitadi", "Bajhang", "Bajura", "Dadeldhura", "Darchula", "Doti", "Kailali", "Kanchanpur"],
};
